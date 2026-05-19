"""Integration tests for auth profile/session preference endpoints."""

from __future__ import annotations

from httpx import AsyncClient


class TestAuthPreferencesEndpoints:
    async def test_get_preferences_returns_defaults(self, client: AsyncClient):
        resp = await client.get("/api/v1/auth/preferences")
        assert resp.status_code == 200
        data = resp.json()
        assert data["theme"] in ("light", "dark")
        assert data["default_chart_timeframe"] == "1d"
        assert data["default_order_quantity"] >= 1

    async def test_update_preferences_accepts_payload(self, client: AsyncClient):
        resp = await client.put(
            "/api/v1/auth/preferences",
            json={
                "display_name": "Test User",
                "theme": "dark",
                "default_order_quantity": 5,
                "default_market": "equity_us",
                "default_instrument_type": "equity",
                "default_order_type": "limit",
                "watchlist_sync_enabled": True,
            },
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "success"
        assert "theme" in data["updated_fields"]

    async def test_update_preferences_rejects_invalid_market(self, client: AsyncClient):
        resp = await client.put(
            "/api/v1/auth/preferences",
            json={"default_market": "commodities"},
        )
        assert resp.status_code == 422

    async def test_update_preferences_rejects_invalid_order_type(self, client: AsyncClient):
        resp = await client.put(
            "/api/v1/auth/preferences",
            json={"default_order_type": "trailing"},
        )
        assert resp.status_code == 422


class TestAuthSessionEndpoints:
    async def test_list_sessions_returns_array(self, client: AsyncClient):
        resp = await client.get("/api/v1/auth/sessions")
        assert resp.status_code == 200
        assert isinstance(resp.json(), list)

    async def test_logout_current_session_handles_empty_session_store(self, client: AsyncClient):
        resp = await client.post("/api/v1/auth/sessions/logout-current")
        assert resp.status_code in (200, 404)

    async def test_revoke_other_sessions_handles_empty_session_store(self, client: AsyncClient):
        resp = await client.post("/api/v1/auth/sessions/revoke-others")
        assert resp.status_code in (200, 404)

    async def test_login_history_returns_array(self, client: AsyncClient):
        resp = await client.get("/api/v1/auth/login-history")
        assert resp.status_code == 200
        assert isinstance(resp.json(), list)
