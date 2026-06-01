"""
Authentication router for issuing JWT tokens.
"""

from __future__ import annotations

import logging
import inspect
from datetime import datetime, timedelta, timezone
from typing import Literal
from uuid import uuid4

from config.settings import get_settings as _get_settings

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from fastapi.security import OAuth2PasswordRequestForm
import jwt
from jwt.exceptions import PyJWTError as JWTError
from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession
from pydantic import BaseModel, Field

from market_ai.db.session import get_db
from market_ai.db.models import User, AuditLog, UserSession, UserPreference
from market_ai.security.auth import (
    ACCESS_TOKEN_EXPIRE_MINUTES,
    ALGORITHM,
    DEV_USERS,
    SECRET_KEY,
    create_access_token,
    get_password_hash,
    oauth2_scheme,
    verify_password,
    get_current_user,
)

logger = logging.getLogger(__name__)

router = APIRouter()


async def _safe_db_add(db: AsyncSession, obj: object) -> None:
    """Call session.add for both real AsyncSession and AsyncMock test sessions."""
    maybe_coro = db.add(obj)
    if inspect.isawaitable(maybe_coro):
        await maybe_coro


class UserPreferencesUpdate(BaseModel):
    display_name: str | None = Field(default=None, max_length=128)
    default_market: Literal["equity_us", "equity_india", "crypto", "index", "forex", "commodity"] | None = None
    default_instrument_type: Literal["equity", "index", "crypto", "forex", "commodity", "option", "future"] | None = None
    theme: str | None = Field(default=None, pattern="^(light|dark)$")
    default_chart_timeframe: Literal["1m", "5m", "15m", "1h", "4h", "1d", "1w", "1M"] | None = None
    default_order_quantity: int | None = Field(default=None, ge=1, le=1000000)
    default_order_type: Literal["market", "limit", "stop", "stop_limit"] | None = None
    notification_preferences: dict | None = None
    saved_layout: dict | None = None
    watchlist_sync_enabled: bool | None = None


def _default_preferences() -> dict:
    return {
        "display_name": None,
        "default_market": None,
        "default_instrument_type": None,
        "theme": "light",
        "default_chart_timeframe": "1d",
        "default_order_quantity": 1,
        "default_order_type": "limit",
        "notification_preferences": {},
        "saved_layout": {},
        "watchlist_sync_enabled": True,
    }


async def _enforce_active_session_retention(
    db: AsyncSession,
    user_id: int,
    max_active_sessions: int = 5,
) -> int:
    """Keep only newest active sessions and revoke older ones."""
    if max_active_sessions < 1:
        max_active_sessions = 1

    result = await db.execute(
        select(UserSession)
        .where(UserSession.user_id == user_id)
        .where(UserSession.is_active == True)
        .where(UserSession.revoked_at.is_(None))
        .order_by(UserSession.issued_at.desc())
    )
    active_sessions = result.scalars().all()
    if len(active_sessions) <= max_active_sessions:
        return 0

    to_revoke = active_sessions[max_active_sessions:]
    now = datetime.now(timezone.utc)
    for session in to_revoke:
        session.is_active = False
        session.revoked_at = now
    return len(to_revoke)


async def _resolve_current_session(
    db: AsyncSession,
    current_user: User,
    token: str | None,
) -> UserSession | None:
    """Resolve the active session from token sid, with fallback to latest active session."""
    session: UserSession | None = None

    if token:
        try:
            payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
            session_token_id = payload.get("sid")
            if session_token_id:
                result = await db.execute(
                    select(UserSession).where(
                        UserSession.user_id == current_user.id,
                        UserSession.session_token_id == session_token_id,
                    )
                )
                session = result.scalar_one_or_none()
        except JWTError:
            session = None

    if session is not None:
        return session

    result = await db.execute(
        select(UserSession)
        .where(UserSession.user_id == current_user.id)
        .where(UserSession.is_active == True)
        .where(UserSession.revoked_at.is_(None))
        .order_by(UserSession.issued_at.desc())
        .limit(1)
    )
    return result.scalar_one_or_none()


@router.post("/token")
async def login_for_access_token(
    request: Request,
    form_data: OAuth2PasswordRequestForm = Depends(),
    db: AsyncSession = Depends(get_db),
):
    """
    OAuth2 compatible token login, gets an access token for future requests.
    """
    result = await db.execute(select(User).where(User.username == form_data.username))
    user = result.scalar_one_or_none()

    # In development/local environments, auto-provision dev users from DEV_USERS registry
    # so that RBAC is exercised with real tokens (no blanket admin bypass).
    if user is None and _get_settings().app_env in ("development", "local"):
        dev_entry = DEV_USERS.get(form_data.username)
        if dev_entry and verify_password(form_data.password, dev_entry["hashed_password"]):
            user = User(
                username=form_data.username,
                email=dev_entry["email"],
                hashed_password=dev_entry["hashed_password"],
                role=dev_entry["role"],
                is_active=True,
            )
            await _safe_db_add(db, user)
            await db.flush()  # assign DB id before session/audit records

    if not user or not verify_password(form_data.password, user.hashed_password):
        # Log failed auth
        audit = AuditLog(
            action="login_failed",
            payload={"username": form_data.username},
            ip_addr=request.client.host if request.client else None,
            outcome="denied",
        )
        await _safe_db_add(db, audit)
        await db.commit()
        
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect username or password",
            headers={"WWW-Authenticate": "Bearer"},
        )

    # Log successful auth
    audit = AuditLog(
        user_id=user.id,
        action="login",
        ip_addr=request.client.host if request.client else None,
        outcome="success",
    )
    await _safe_db_add(db, audit)
    await db.commit()

    access_token_expires = timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    session_token_id = uuid4().hex
    expires_at = datetime.now(timezone.utc) + access_token_expires

    await _safe_db_add(
        db,
        UserSession(
            user_id=user.id,
            session_token_id=session_token_id,
            user_agent=request.headers.get("user-agent"),
            ip_addr=request.client.host if request.client else None,
            expires_at=expires_at,
            last_seen_at=datetime.now(timezone.utc),
            is_active=True,
        )
    )

    access_token = create_access_token(
        data={"sub": user.username, "scopes": [user.role], "sid": session_token_id},
        expires_delta=access_token_expires
    )

    revoked_count = await _enforce_active_session_retention(
        db=db,
        user_id=user.id,
        max_active_sessions=5,
    )
    if revoked_count:
        await _safe_db_add(
            db,
            AuditLog(
                user_id=user.id,
                action="session_retention_enforced",
                entity_type="session",
                entity_id=session_token_id,
                payload={"revoked_count": revoked_count, "max_active_sessions": 5},
                outcome="success",
            ),
        )

    await db.commit()
    
    return {"access_token": access_token, "token_type": "bearer"}


@router.get("/me")
async def read_users_me(current_user: User = Depends(get_current_user)):
    """
    Get current logged in user profile.
    """
    return {
        "id": current_user.id,
        "username": current_user.username,
        "email": current_user.email,
        "role": current_user.role,
        "is_active": current_user.is_active,
    }


@router.get("/sessions")
async def list_my_sessions(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """List active and historical sessions for the authenticated user."""
    result = await db.execute(
        select(UserSession)
        .where(UserSession.user_id == current_user.id)
        .order_by(UserSession.issued_at.desc())
    )
    sessions = result.scalars().all()
    return [
        {
            "session_token_id": s.session_token_id,
            "issued_at": s.issued_at.isoformat() if s.issued_at else None,
            "expires_at": s.expires_at.isoformat() if s.expires_at else None,
            "last_seen_at": s.last_seen_at.isoformat() if s.last_seen_at else None,
            "revoked_at": s.revoked_at.isoformat() if s.revoked_at else None,
            "is_active": s.is_active,
            "ip_addr": s.ip_addr,
            "user_agent": s.user_agent,
        }
        for s in sessions
    ]


@router.post("/sessions/{session_token_id}/revoke")
async def revoke_session(
    session_token_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Revoke a specific session owned by the authenticated user."""
    result = await db.execute(
        select(UserSession).where(
            UserSession.user_id == current_user.id,
            UserSession.session_token_id == session_token_id,
        )
    )
    session = result.scalar_one_or_none()
    if session is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Session not found")

    now = datetime.now(timezone.utc)
    session.is_active = False
    session.revoked_at = now

    await _safe_db_add(
        db,
        AuditLog(
            user_id=current_user.id,
            action="revoke_session",
            entity_type="session",
            entity_id=session_token_id,
            payload={"revoked_at": now.isoformat()},
            outcome="success",
        )
    )
    await db.commit()
    return {"status": "success", "session_token_id": session_token_id, "revoked_at": now.isoformat()}


@router.post("/sessions/logout-current")
async def logout_current_session(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    token: str | None = Depends(oauth2_scheme),
):
    """Revoke the currently active session for the authenticated user."""
    session = await _resolve_current_session(db=db, current_user=current_user, token=token)
    if session is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Active session not found")

    now = datetime.now(timezone.utc)
    session.is_active = False
    session.revoked_at = now

    await _safe_db_add(
        db,
        AuditLog(
            user_id=current_user.id,
            action="logout_current_session",
            entity_type="session",
            entity_id=session.session_token_id,
            payload={"revoked_at": now.isoformat()},
            outcome="success",
        ),
    )
    await db.commit()

    return {
        "status": "success",
        "session_token_id": session.session_token_id,
        "revoked_at": now.isoformat(),
    }


@router.post("/sessions/revoke-others")
async def revoke_other_sessions(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    token: str | None = Depends(oauth2_scheme),
):
    """Revoke all other active sessions for the current user and keep the current session."""
    current_session = await _resolve_current_session(db=db, current_user=current_user, token=token)
    if current_session is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Active session not found")

    result = await db.execute(
        select(UserSession)
        .where(UserSession.user_id == current_user.id)
        .where(UserSession.is_active == True)
        .where(UserSession.revoked_at.is_(None))
        .where(UserSession.id != current_session.id)
    )
    others = result.scalars().all()

    now = datetime.now(timezone.utc)
    for session in others:
        session.is_active = False
        session.revoked_at = now

    await _safe_db_add(
        db,
        AuditLog(
            user_id=current_user.id,
            action="revoke_other_sessions",
            entity_type="session",
            entity_id=current_session.session_token_id,
            payload={"revoked_count": len(others), "revoked_at": now.isoformat()},
            outcome="success",
        ),
    )
    await db.commit()

    return {
        "status": "success",
        "current_session_token_id": current_session.session_token_id,
        "revoked_count": len(others),
        "revoked_at": now.isoformat(),
    }


@router.get("/login-history")
async def get_login_history(
    limit: int = Query(20, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Return recent authentication-related audit events for the current user."""
    result = await db.execute(
        select(AuditLog)
        .where(AuditLog.user_id == current_user.id)
        .where(
            AuditLog.action.in_(
                [
                    "login",
                    "login_failed",
                    "revoke_session",
                    "logout_current_session",
                    "revoke_other_sessions",
                ]
            )
        )
        .order_by(desc(AuditLog.created_at))
        .limit(limit)
    )
    logs = result.scalars().all()
    return [
        {
            "action": log.action,
            "outcome": log.outcome,
            "ip_addr": log.ip_addr,
            "payload": log.payload,
            "created_at": log.created_at.isoformat() if log.created_at else None,
        }
        for log in logs
    ]


@router.get("/preferences")
async def get_user_preferences(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Return persisted user preferences or sensible defaults."""
    result = await db.execute(select(UserPreference).where(UserPreference.user_id == current_user.id))
    pref = result.scalar_one_or_none()
    if pref is None:
        return _default_preferences()

    return {
        "display_name": pref.display_name,
        "default_market": pref.default_market,
        "default_instrument_type": pref.default_instrument_type,
        "theme": pref.theme,
        "default_chart_timeframe": pref.default_chart_timeframe,
        "default_order_quantity": pref.default_order_quantity,
        "default_order_type": pref.default_order_type,
        "notification_preferences": pref.notification_preferences or {},
        "saved_layout": pref.saved_layout or {},
        "watchlist_sync_enabled": pref.watchlist_sync_enabled,
    }


@router.put("/preferences")
async def update_user_preferences(
    payload: UserPreferencesUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Create or update profile and preference settings for the authenticated user."""
    result = await db.execute(select(UserPreference).where(UserPreference.user_id == current_user.id))
    pref = result.scalar_one_or_none()
    if pref is None:
        pref = UserPreference(user_id=current_user.id)
        await _safe_db_add(db, pref)

    updates = payload.model_dump(exclude_unset=True)
    for key, value in updates.items():
        setattr(pref, key, value)

    await _safe_db_add(
        db,
        AuditLog(
            user_id=current_user.id,
            action="update_user_preferences",
            entity_type="user",
            entity_id=str(current_user.id),
            payload={"updated_fields": sorted(list(updates.keys()))},
            outcome="success",
        )
    )
    await db.commit()

    return {
        "status": "success",
        "updated_fields": sorted(list(updates.keys())),
    }
