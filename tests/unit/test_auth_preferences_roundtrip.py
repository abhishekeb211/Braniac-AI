from __future__ import annotations

from types import SimpleNamespace

import pytest

from market_ai.db.models import UserPreference, User
from services.api.routers.auth import (
    UserPreferencesUpdate,
    get_user_preferences,
    update_user_preferences,
)


class _ResultOne:
    def __init__(self, value):
        self._value = value

    def scalar_one_or_none(self):
        return self._value


class _FakeDB:
    def __init__(self):
        self.pref: UserPreference | None = None
        self.audit_events: list[object] = []

    async def execute(self, stmt):
        text = str(stmt)
        if "user_preferences" in text:
            return _ResultOne(self.pref)
        return _ResultOne(None)

    def add(self, obj):
        if isinstance(obj, UserPreference):
            self.pref = obj
        else:
            self.audit_events.append(obj)

    async def commit(self):
        return None


@pytest.mark.asyncio
async def test_preferences_roundtrip_create_update_get():
    db = _FakeDB()
    user = User(id=77, username="phase1_user", role="user", is_active=True)

    initial = await get_user_preferences(current_user=user, db=db)
    assert initial["theme"] == "light"
    assert initial["default_chart_timeframe"] == "1d"

    payload = UserPreferencesUpdate(
        display_name="Phase One",
        default_market="equity_us",
        default_instrument_type="equity",
        theme="dark",
        default_chart_timeframe="1h",
        default_order_quantity=25,
        default_order_type="limit",
        notification_preferences={"email": True},
        saved_layout={"layout": "grid"},
        watchlist_sync_enabled=False,
    )

    update_resp = await update_user_preferences(payload=payload, current_user=user, db=db)
    assert update_resp["status"] == "success"
    assert "theme" in update_resp["updated_fields"]

    fetched = await get_user_preferences(current_user=user, db=db)
    assert fetched["display_name"] == "Phase One"
    assert fetched["default_market"] == "equity_us"
    assert fetched["default_instrument_type"] == "equity"
    assert fetched["theme"] == "dark"
    assert fetched["default_chart_timeframe"] == "1h"
    assert fetched["default_order_quantity"] == 25
    assert fetched["default_order_type"] == "limit"
    assert fetched["notification_preferences"] == {"email": True}
    assert fetched["saved_layout"] == {"layout": "grid"}
    assert fetched["watchlist_sync_enabled"] is False
    assert len(db.audit_events) >= 1
