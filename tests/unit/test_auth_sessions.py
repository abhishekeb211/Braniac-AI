from __future__ import annotations

from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest

from market_ai.db.models import User, UserSession
from services.api.routers.auth import (
    _enforce_active_session_retention,
    logout_current_session,
    revoke_other_sessions,
)


class _ResultOne:
    def __init__(self, value):
        self._value = value

    def scalar_one_or_none(self):
        return self._value


class _ResultMany:
    def __init__(self, values):
        self._values = values

    def scalars(self):
        return SimpleNamespace(all=lambda: self._values)


@pytest.mark.asyncio
async def test_logout_current_session_revokes_active_session():
    user = User(id=10, username="u", role="user", is_active=True)
    current = UserSession(
        id=101,
        user_id=10,
        session_token_id="sid-current",
        is_active=True,
        issued_at=datetime.now(timezone.utc) - timedelta(minutes=5),
        expires_at=datetime.now(timezone.utc) + timedelta(minutes=30),
    )

    db = AsyncMock()
    db.execute = AsyncMock(return_value=_ResultOne(current))
    db.add = MagicMock()

    response = await logout_current_session(current_user=user, db=db, token=None)

    assert response["status"] == "success"
    assert response["session_token_id"] == "sid-current"
    assert current.is_active is False
    assert current.revoked_at is not None
    db.commit.assert_awaited_once()


@pytest.mark.asyncio
async def test_revoke_other_sessions_only_revokes_non_current():
    user = User(id=22, username="u2", role="user", is_active=True)
    current = UserSession(
        id=201,
        user_id=22,
        session_token_id="sid-keep",
        is_active=True,
        issued_at=datetime.now(timezone.utc) - timedelta(minutes=2),
        expires_at=datetime.now(timezone.utc) + timedelta(minutes=30),
    )
    other_one = UserSession(
        id=202,
        user_id=22,
        session_token_id="sid-revoke-1",
        is_active=True,
        issued_at=datetime.now(timezone.utc) - timedelta(minutes=10),
        expires_at=datetime.now(timezone.utc) + timedelta(minutes=20),
    )
    other_two = UserSession(
        id=203,
        user_id=22,
        session_token_id="sid-revoke-2",
        is_active=True,
        issued_at=datetime.now(timezone.utc) - timedelta(minutes=20),
        expires_at=datetime.now(timezone.utc) + timedelta(minutes=10),
    )

    db = AsyncMock()
    db.execute = AsyncMock(side_effect=[_ResultOne(current), _ResultMany([other_one, other_two])])
    db.add = MagicMock()

    response = await revoke_other_sessions(current_user=user, db=db, token=None)

    assert response["status"] == "success"
    assert response["current_session_token_id"] == "sid-keep"
    assert response["revoked_count"] == 2

    assert current.is_active is True
    assert current.revoked_at is None

    assert other_one.is_active is False
    assert other_two.is_active is False
    assert other_one.revoked_at is not None
    assert other_two.revoked_at is not None
    db.commit.assert_awaited_once()


@pytest.mark.asyncio
async def test_session_retention_revokes_oldest_active_sessions():
    now = datetime.now(timezone.utc)
    sessions = [
        UserSession(id=1, user_id=50, session_token_id="s1", is_active=True, issued_at=now - timedelta(minutes=1), expires_at=now + timedelta(minutes=60)),
        UserSession(id=2, user_id=50, session_token_id="s2", is_active=True, issued_at=now - timedelta(minutes=2), expires_at=now + timedelta(minutes=60)),
        UserSession(id=3, user_id=50, session_token_id="s3", is_active=True, issued_at=now - timedelta(minutes=3), expires_at=now + timedelta(minutes=60)),
        UserSession(id=4, user_id=50, session_token_id="s4", is_active=True, issued_at=now - timedelta(minutes=4), expires_at=now + timedelta(minutes=60)),
    ]

    db = AsyncMock()
    db.execute = AsyncMock(return_value=_ResultMany(sessions))

    revoked = await _enforce_active_session_retention(db=db, user_id=50, max_active_sessions=2)

    assert revoked == 2
    assert sessions[0].is_active is True
    assert sessions[1].is_active is True
    assert sessions[2].is_active is False
    assert sessions[3].is_active is False
    assert sessions[2].revoked_at is not None
    assert sessions[3].revoked_at is not None
