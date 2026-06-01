"""
Unit tests for services/api/routers/paper_trades.py

Tests the kill-switch toggle, bot-lock toggle, dashboard stats (daily P&L filtering,
drawdown breach), using FastAPI's TestClient with a fully mocked async DB session
and mocked safety_state singleton.
"""
from __future__ import annotations

import pytest
from datetime import datetime, timezone, timedelta
from unittest import mock

from fastapi import FastAPI
from fastapi.testclient import TestClient

from services.api.routers.paper_trades import router
from market_ai.safety.state import SafetyStateManager


# ── App fixture ───────────────────────────────────────────────────────────────

@pytest.fixture(scope="module")
def app():
    application = FastAPI()
    application.include_router(router, prefix="/paper-trades")
    return application


@pytest.fixture(scope="module")
def client(app):
    return TestClient(app)


# ── DB mock helpers ───────────────────────────────────────────────────────────

def _mock_trade(
    *,
    id: int = 1,
    status: str = "CLOSED",
    points_pnl: float = 10.0,
    closed_at: datetime | None = None,
    entry_price: float = 100.0,
    exit_price: float | None = 110.0,
):
    t = mock.MagicMock()
    t.id = id
    t.status = status
    t.points_pnl = points_pnl
    t.closed_at = closed_at or datetime.now(timezone.utc)
    t.entry_price = entry_price
    t.exit_price = exit_price
    return t


def _make_db(trades: list) -> mock.AsyncMock:
    """Create a mock AsyncSession that returns the given trades list for any execute()."""
    db = mock.AsyncMock()
    result_mock = mock.MagicMock()
    result_mock.__iter__ = mock.Mock(return_value=iter([(t,) for t in trades]))
    db.execute.return_value = result_mock
    return db


# ── Override DB dependency ────────────────────────────────────────────────────

def _override_db(trades: list):
    """Return an async generator that yields the mocked DB session."""
    db = _make_db(trades)

    async def _get_db():
        yield db

    return _get_db


# ── Kill-switch tests ─────────────────────────────────────────────────────────

class TestKillSwitch:
    def test_toggle_kill_switch_on(self, app, client):
        from market_ai.db.session import get_db
        from market_ai.safety.state import safety_state

        app.dependency_overrides[get_db] = _override_db([])
        original = safety_state.kill_switch_active
        try:
            resp = client.post("/paper-trades/kill-switch", json={"active": True})
            assert resp.status_code == 200
            data = resp.json()
            assert data["kill_switch_active"] is True
            assert safety_state.kill_switch_active is True
        finally:
            safety_state.kill_switch_active = original
            app.dependency_overrides.clear()

    def test_toggle_kill_switch_off(self, app, client):
        from market_ai.db.session import get_db
        from market_ai.safety.state import safety_state

        app.dependency_overrides[get_db] = _override_db([])
        safety_state.kill_switch_active = True
        try:
            resp = client.post("/paper-trades/kill-switch", json={"active": False})
            assert resp.status_code == 200
            assert resp.json()["kill_switch_active"] is False
            assert safety_state.kill_switch_active is False
        finally:
            safety_state.kill_switch_active = False
            app.dependency_overrides.clear()


# ── Bot-lock tests ────────────────────────────────────────────────────────────

class TestBotLock:
    def test_toggle_bot_lock_on(self, client):
        from market_ai.safety.state import safety_state

        original = safety_state.bot_lock_active
        try:
            resp = client.post("/paper-trades/lock", json={"active": True})
            assert resp.status_code == 200
            assert resp.json()["bot_lock_active"] is True
            assert safety_state.bot_lock_active is True
        finally:
            safety_state.bot_lock_active = original

    def test_toggle_bot_lock_off(self, client):
        from market_ai.safety.state import safety_state

        safety_state.bot_lock_active = True
        try:
            resp = client.post("/paper-trades/lock", json={"active": False})
            assert resp.status_code == 200
            assert resp.json()["bot_lock_active"] is False
        finally:
            safety_state.bot_lock_active = False


# ── Dashboard stats tests ─────────────────────────────────────────────────────

class TestDashboardStats:
    def test_daily_pnl_counts_only_today_trades(self, app, client):
        from market_ai.db.session import get_db
        from market_ai.safety.state import safety_state

        now = datetime.now(timezone.utc)
        yesterday = now - timedelta(days=1)

        trade_today = _mock_trade(id=1, status="CLOSED", points_pnl=50.0, closed_at=now)
        trade_yesterday = _mock_trade(id=2, status="CLOSED", points_pnl=999.0, closed_at=yesterday)

        app.dependency_overrides[get_db] = _override_db([trade_today, trade_yesterday])
        safety_state.kill_switch_active = False
        safety_state.bot_lock_active = False

        try:
            resp = client.get("/paper-trades/dashboard")
            assert resp.status_code == 200
            data = resp.json()
            # daily_pnl must only include today's trade (50.0), not yesterday's (999.0)
            assert data["daily_points_pnl"] == pytest.approx(50.0, abs=1.0)
        finally:
            app.dependency_overrides.clear()

    def test_drawdown_breach_when_daily_loss_exceeds_limit(self, app, client):
        from market_ai.db.session import get_db

        now = datetime.now(timezone.utc)
        losing_trade = _mock_trade(id=1, status="CLOSED", points_pnl=-250.0, closed_at=now)

        app.dependency_overrides[get_db] = _override_db([losing_trade])

        try:
            resp = client.get("/paper-trades/dashboard")
            assert resp.status_code == 200
            assert resp.json()["is_drawdown_breached"] is True
        finally:
            app.dependency_overrides.clear()

    def test_no_drawdown_breach_when_within_limit(self, app, client):
        from market_ai.db.session import get_db

        now = datetime.now(timezone.utc)
        small_loss = _mock_trade(id=1, status="CLOSED", points_pnl=-50.0, closed_at=now)

        app.dependency_overrides[get_db] = _override_db([small_loss])

        try:
            resp = client.get("/paper-trades/dashboard")
            assert resp.status_code == 200
            assert resp.json()["is_drawdown_breached"] is False
        finally:
            app.dependency_overrides.clear()

    def test_no_trades_returns_zero_stats(self, app, client):
        from market_ai.db.session import get_db

        app.dependency_overrides[get_db] = _override_db([])

        try:
            resp = client.get("/paper-trades/dashboard")
            assert resp.status_code == 200
            data = resp.json()
            assert data["total_points_pnl"] == 0.0
            assert data["daily_points_pnl"] == 0.0
            assert data["win_rate"] == 0.0
            assert data["active_trades_count"] == 0
        finally:
            app.dependency_overrides.clear()

    def test_active_trades_counted_separately(self, app, client):
        from market_ai.db.session import get_db

        open_trade = _mock_trade(id=1, status="OPEN", points_pnl=0.0, closed_at=None)
        closed_trade = _mock_trade(id=2, status="CLOSED", points_pnl=10.0)

        app.dependency_overrides[get_db] = _override_db([open_trade, closed_trade])

        try:
            resp = client.get("/paper-trades/dashboard")
            assert resp.status_code == 200
            data = resp.json()
            assert data["active_trades_count"] == 1
        finally:
            app.dependency_overrides.clear()
