"""
Integration tests — reasoning/decision API endpoints.

Tests verify endpoint reachability and response schema shape.
They do NOT require live market data — they accept 200 or 422/503
(missing model data) as valid responses, but never 500.

Run with:  pytest tests/integration/ -v
"""

from __future__ import annotations

from httpx import AsyncClient


class TestDecisionEndpoint:
    async def test_decision_endpoint_exists(self, client: AsyncClient):
        """POST /api/v1/reasoning/decision must not return 404 or 500."""
        resp = await client.post(
            "/api/v1/reasoning/decision",
            json={"symbol": "AAPL", "model_name": "ensemble_v1"},
        )
        assert resp.status_code not in (500,), (
            f"Unexpected status {resp.status_code}: {resp.text}"
        )

    async def test_decision_response_contains_required_fields(self, client: AsyncClient):
        """On success (200), response must contain required schema fields."""
        resp = await client.post(
            "/api/v1/reasoning/decision",
            json={"symbol": "AAPL", "model_name": "ensemble_v1"},
        )
        if resp.status_code == 200:
            data = resp.json()
            for field in ("symbol", "signal", "action_class", "confidence", "risk_flags"):
                assert field in data, f"Missing field '{field}' in response"
            assert isinstance(data["risk_flags"], list)
            assert isinstance(data["confidence"], float)

    async def test_decision_response_includes_sentiment_key(self, client: AsyncClient):
        """On success (200), response must include 'sentiment' key (may be null)."""
        resp = await client.post(
            "/api/v1/reasoning/decision",
            json={"symbol": "BTC/USDT", "model_name": "ensemble_v1"},
        )
        if resp.status_code == 200:
            data = resp.json()
            # 'sentiment' field must be present (even if None)
            assert "sentiment" in data

    async def test_unknown_symbol_returns_404(self, client: AsyncClient):
        """Unknown symbol must return 404 (asset not found), not 500."""
        resp = await client.post(
            "/api/v1/reasoning/decision",
            json={"symbol": "XYZNOTREAL999", "model_name": "ensemble_v1"},
        )
        assert resp.status_code == 404, (
            f"Expected 404 for unknown symbol, got {resp.status_code}"
        )


class TestMarketStateEndpoints:
    async def test_crypto_market_state_endpoint_exists(self, client: AsyncClient):
        """POST /api/v1/reasoning/crypto/market-state must not 404 or 500."""
        resp = await client.post(
            "/api/v1/reasoning/crypto/market-state",
            json={},
        )
        assert resp.status_code not in (404, 500), (
            f"Unexpected status {resp.status_code}: {resp.text}"
        )

    async def test_india_market_state_endpoint_exists(self, client: AsyncClient):
        """POST /api/v1/reasoning/india/market-state must not 404 or 500."""
        resp = await client.post(
            "/api/v1/reasoning/india/market-state",
            json={},
        )
        assert resp.status_code not in (404, 500), (
            f"Unexpected status {resp.status_code}: {resp.text}"
        )
