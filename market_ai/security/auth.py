"""
Authentication and Authorization module using JWT and Passlib.
"""

from __future__ import annotations

import logging
import inspect
from datetime import datetime, timedelta, timezone
from typing import Optional, Callable

from fastapi import Depends, HTTPException, Security, status
from fastapi.security import OAuth2PasswordBearer, SecurityScopes
import jwt
from jwt.exceptions import PyJWTError as JWTError
from passlib.context import CryptContext
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from config.settings import get_settings
from market_ai.db.session import get_db
from market_ai.db.models import User, UserSession

logger = logging.getLogger(__name__)
settings = get_settings()

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

# Use secret key from settings
SECRET_KEY = settings.secret_key
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = settings.access_token_expire_minutes

# Dev-only credential registry — used by the /token endpoint in development/local
# environments so that RBAC is exercised properly (no blanket admin bypass).
# Passwords: admin → "Braniac@"  |  Guest → "admin@123"
DEV_USERS: dict[str, dict] = {
    "admin": {
        "hashed_password": "$2b$12$Xfdy.xZ8RDVgKXd5il.emO7APYieLueAgkx1v8/KntkUGPpbW.Y6K",
        "role": "admin",
        "email": "admin@dev.local",
    },
    "Guest": {
        "hashed_password": "$2b$12$B1r3u5VMHCh/lfwpNvSx5u38PlQBlA0gINZ3KzLWkzzdN0SVZ8Qki",
        "role": "user",
        "email": "guest@dev.local",
    },
}

# Scopes mapping for OpenAPI docs
SCOPES = {
    "admin": "Administrative privileges: create users, train/promote models, run backtests.",
    "user": "Standard user: access dashboard, view data, trigger basic endpoints.",
    "read-only": "Read-only access: view dashboard, but cannot trigger computation.",
}

oauth2_scheme = OAuth2PasswordBearer(
    tokenUrl="/api/v1/auth/token",
    scopes=SCOPES,
    auto_error=False
)


class TokenData(BaseModel):
    username: str
    scopes: list[str] = []
    session_id: Optional[str] = None


def verify_password(plain_password: str, hashed_password: str) -> bool:
    return pwd_context.verify(plain_password, hashed_password)


def get_password_hash(password: str) -> str:
    return pwd_context.hash(password)


def create_access_token(data: dict, expires_delta: Optional[timedelta] = None) -> str:
    to_encode = data.copy()
    if expires_delta:
        expire = datetime.now(timezone.utc) + expires_delta
    else:
        expire = datetime.now(timezone.utc) + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    to_encode.update({"exp": expire})
    encoded_jwt = jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)
    return encoded_jwt


async def get_current_user(
    security_scopes: SecurityScopes,
    token: Optional[str] = Depends(oauth2_scheme),
    db: AsyncSession = Depends(get_db),
) -> User:
    """Dependency to get the authenticated user and enforce RBAC scopes."""
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Not authenticated",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if security_scopes.scopes:
        authenticate_value = f'Bearer scope="{security_scopes.scope_str}"'
    else:
        authenticate_value = "Bearer"

    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": authenticate_value},
    )

    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        username: str = payload.get("sub")
        if username is None:
            raise credentials_exception
        token_scopes = payload.get("scopes", [])
        token_data = TokenData(
            username=username,
            scopes=token_scopes,
            session_id=payload.get("sid"),
        )
    except JWTError:
        raise credentials_exception

    # Database lookup
    result = await db.execute(select(User).where(User.username == token_data.username))
    user = result.scalar_one_or_none()

    if user is None:
        raise credentials_exception
    if not user.is_active:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Inactive user")

    # Enforce server-side session validity for tokens that include a session ID.
    if token_data.session_id:
        session_result = await db.execute(
            select(UserSession).where(
                UserSession.session_token_id == token_data.session_id,
                UserSession.user_id == user.id,
            )
        )
        active_session = session_result.scalar_one_or_none()
        now = datetime.now(timezone.utc)
        if (
            active_session is None
            or not active_session.is_active
            or active_session.revoked_at is not None
            or active_session.expires_at <= now
        ):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Session expired or revoked",
                headers={"WWW-Authenticate": authenticate_value},
            )

        # Refresh last-seen metadata for active sessions.
        active_session.last_seen_at = now
        if hasattr(db, "flush"):
            maybe_coro = db.flush()
            if inspect.isawaitable(maybe_coro):
                await maybe_coro

    # Scope validation (RBAC)
    # Role inheritance: admin > user > read-only
    # Note: the token's scope list should contain the user's role.
    has_access = True
    for scope in security_scopes.scopes:
        if scope not in token_data.scopes:
            # Check implicit access
            if scope == "user" and "admin" in token_data.scopes:
                continue
            if scope == "read-only" and ("admin" in token_data.scopes or "user" in token_data.scopes):
                continue
            has_access = False
            break

    if not has_access:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not enough permissions",
            headers={"WWW-Authenticate": authenticate_value},
        )

    return user


def generate_jwt_token(data: dict, expires_delta: Optional[timedelta] = None) -> str:
    """Wrapper/alias for create_access_token to conform with Phase 3 blueprint."""
    return create_access_token(data=data, expires_delta=expires_delta)


def verify_scopes(required_scopes: list[str]) -> Callable:
    """Dependency factory to enforce RBAC scopes."""
    
    async def dependency(
        security_scopes: SecurityScopes,
        user: User = Security(get_current_user)
    ) -> User:
        user_scopes = [user.role] if hasattr(user, "role") else []
        has_access = True
        for scope in required_scopes:
            if scope not in user_scopes:
                if scope == "user" and "admin" in user_scopes:
                    continue
                if scope == "read-only" and ("admin" in user_scopes or "user" in user_scopes):
                    continue
                has_access = False
                break

        if not has_access:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Not enough permissions",
            )
        return user
    return dependency


async def require_admin_user(current_user: User = Depends(get_current_user)) -> User:
    """Explicit admin guard used by sensitive endpoints for deterministic RBAC checks."""
    if getattr(current_user, "role", None) != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin privileges required",
        )
    return current_user

