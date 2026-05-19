from __future__ import annotations

from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import pytest
from fastapi import HTTPException
from fastapi.security import SecurityScopes

from market_ai.db.models import User, UserSession
from market_ai.security.auth import create_access_token, get_current_user


class _ResultOne:
    def __init__(self, value):
        self._value = value

    def scalar_one_or_none(self):
        return self._value


@pytest.mark.asyncio
async def test_get_current_user_updates_last_seen_for_valid_session():
    with patch("market_ai.security.auth.settings") as mock_settings:
        mock_settings.app_env = "production"

        user = User(id=7, username="alice", role="user", is_active=True)
        session = UserSession(
            id=1,
            user_id=7,
            session_token_id="sid-1",
            is_active=True,
            expires_at=datetime.now(timezone.utc) + timedelta(minutes=30),
            last_seen_at=None,
        )

        db = AsyncMock()
        db.execute = AsyncMock(side_effect=[_ResultOne(user), _ResultOne(session)])
        db.flush = AsyncMock()

        token = create_access_token(data={"sub": "alice", "scopes": ["user"], "sid": "sid-1"})
        result = await get_current_user(SecurityScopes(scopes=[]), token=token, db=db)

        assert result.username == "alice"
        assert session.last_seen_at is not None
        db.flush.assert_awaited_once()


@pytest.mark.asyncio
async def test_get_current_user_rejects_revoked_session():
    with patch("market_ai.security.auth.settings") as mock_settings:
        mock_settings.app_env = "production"

        user = User(id=9, username="bob", role="user", is_active=True)
        session = UserSession(
            id=2,
            user_id=9,
            session_token_id="sid-2",
            is_active=False,
            revoked_at=datetime.now(timezone.utc),
            expires_at=datetime.now(timezone.utc) + timedelta(minutes=30),
        )

        db = AsyncMock()
        db.execute = AsyncMock(side_effect=[_ResultOne(user), _ResultOne(session)])
        db.flush = AsyncMock()

        token = create_access_token(data={"sub": "bob", "scopes": ["user"], "sid": "sid-2"})

        with pytest.raises(HTTPException) as exc:
            await get_current_user(SecurityScopes(scopes=[]), token=token, db=db)

        assert exc.value.status_code == 401
        assert "Session expired or revoked" in exc.value.detail
