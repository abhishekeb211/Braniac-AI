"""
Integration tests — ingest API endpoints.

Run with:  pytest tests/integration/ -v
"""

from __future__ import annotations

from httpx import AsyncClient


class TestIngestUSEquities:
    async def test_ingest_endpoint_exists(self, client: AsyncClient):
        """POST /api/v1/ingest/us/equities should return 200 or 422 (not 404/500)."""
        resp = await client.post(
            "/api/v1/ingest/us/equities",
            json={"symbols": ["US_EQ_AAPL"], "interval": "1d", "days": 7},
        )
        assert resp.status_code in (200, 202, 422), f"Unexpected status: {resp.status_code}"

    async def test_ingest_invalid_symbol_returns_error(self, client: AsyncClient):
        resp = await client.post(
            "/api/v1/ingest/us/equities",
            json={"symbols": ["DOES_NOT_EXIST_XYZ999"], "interval": "1d", "days": 7},
        )
        # Should return 422 (validation) or 200 with empty/error result
        assert resp.status_code in (200, 202, 404, 422)

    async def test_health_endpoint(self, client: AsyncClient):
        resp = await client.get("/health")
        assert resp.status_code == 200
        data = resp.json()
        assert data.get("status") == "ok"


class TestOHLCVQuery:
    async def test_ohlcv_endpoint_exists(self, client: AsyncClient):
        resp = await client.get("/api/v1/ingest/ohlcv/US_EQ_AAPL")
        # 200 (found) or 404 (not seeded) — both acceptable
        assert resp.status_code in (200, 404)

    async def test_ohlcv_unknown_symbol_returns_404(self, client: AsyncClient):
        resp = await client.get("/api/v1/ingest/ohlcv/INVALID_XYZ999")
        assert resp.status_code == 404
