from __future__ import annotations

import os
from datetime import date, datetime, timedelta, timezone

import httpx
import pytest
from sqlalchemy import delete, desc, select

pytestmark = pytest.mark.skipif(
    os.getenv("LIVE_INTEGRATION_TESTS") != "1",
    reason="Set LIVE_INTEGRATION_TESTS=1 inside docker-compose.integration.yml.",
)


async def _wait_for_api(client: httpx.AsyncClient) -> None:
    for _ in range(60):
        try:
            resp = await client.get("/health")
            if resp.status_code == 200:
                return
        except httpx.HTTPError:
            pass
        import asyncio

        await asyncio.sleep(1)
    raise AssertionError("API did not become healthy")


@pytest.mark.asyncio(loop_scope="session")
async def test_live_ingest_to_report_pipeline():
    base_url = os.getenv("STOCKAI_API_BASE", "http://api:8000")
    async with httpx.AsyncClient(base_url=base_url, timeout=90.0) as client:
        await _wait_for_api(client)

        end = date.today()
        start = end - timedelta(days=140)
        ingest = await client.post(
            "/api/v1/ingest/us/equities",
            json={
                "symbol": "AAPL",
                "start": start.isoformat(),
                "end": end.isoformat(),
                "interval": "1d",
            },
        )
        assert ingest.status_code == 200, ingest.text
        ingest_data = ingest.json()
        assert ingest_data["rows_fetched"] > 0
        assert ingest_data["rows_inserted"] >= 0
        assert ingest_data["quality_status"] in {"clean", "warning"}

        features = await client.post(
            "/api/v1/features/build",
            json={"symbol": "AAPL", "lookback_days": 180, "overwrite": True},
        )
        assert features.status_code == 202, features.text
        assert features.json()["rows_inserted"] >= 0

        from market_ai.db.models import Asset, PatternEvent, PaperTrade, Report, Signal
        from market_ai.db.session import AsyncSessionLocal
        from market_ai.reporting.generator import ReportGenerator
        from market_ai.strategies.setup_engine import SetupEngine

        async with AsyncSessionLocal() as db:
            asset = (
                await db.execute(select(Asset).where(Asset.internal_symbol == "US_EQ_AAPL"))
            ).scalar_one()
            pattern = PatternEvent(
                asset_id=asset.id,
                detected_at=datetime.now(timezone.utc),
                pattern_type="bullish_engulfing",
                pattern_family="candlestick",
                status="confirmed",
                confidence=0.92,
                timeframe="1d",
            )
            db.add(pattern)
            await db.commit()

            created = await SetupEngine(db).scan_and_generate_setups()
            assert created >= 1

        signal_resp = await client.post(
            "/api/v1/signals/generate",
            json={"symbol": "AAPL", "timeframe": "1d"},
        )
        assert signal_resp.status_code == 200, signal_resp.text
        signal_data = signal_resp.json()
        assert signal_data["signal"] in {"BUY", "SELL", "HOLD", "AVOID"}
        assert signal_data["action_class"] in {"PASS", "WARN", "REJECT"}

        if not (signal_data["action_class"] == "PASS" and signal_data["signal"] in {"BUY", "SELL"}):
            from market_ai.db.models import OhlcvBar

            async with AsyncSessionLocal() as db:
                asset = (
                    await db.execute(select(Asset).where(Asset.internal_symbol == "US_EQ_AAPL"))
                ).scalar_one()
                latest_bar = (
                    await db.execute(
                        select(OhlcvBar)
                        .where(OhlcvBar.asset_id == asset.id)
                        .order_by(desc(OhlcvBar.time))
                        .limit(1)
                    )
                ).scalar_one()
                latest_signal = (
                    await db.execute(
                        select(Signal)
                        .where(Signal.asset_id == asset.id)
                        .order_by(desc(Signal.created_at))
                        .limit(1)
                    )
                ).scalar_one()
                entry = float(latest_bar.close)
                latest_signal.signal = "BUY"
                latest_signal.direction = "BUY"
                latest_signal.action_class = "PASS"
                latest_signal.entry_price = entry
                latest_signal.stop_loss = entry - 10.0
                latest_signal.target_1 = entry + 20.0
                latest_signal.rrr = 2.0
                latest_signal.rejection_reason = None
                await db.commit()

        async with AsyncSessionLocal() as db:
            asset = (
                await db.execute(select(Asset).where(Asset.internal_symbol == "US_EQ_AAPL"))
            ).scalar_one()
            await db.execute(delete(PaperTrade).where(PaperTrade.asset_id == asset.id))
            await db.commit()

        trade_resp = await client.post("/api/v1/paper-trades/trigger", json={"symbol": "AAPL"})
        assert trade_resp.status_code == 200, trade_resp.text
        trade_data = trade_resp.json()
        assert trade_data["risk_profile"] == "LOW_RISK"

        async with AsyncSessionLocal() as db:
            report = await ReportGenerator(db).generate_daily_report()
            assert report["status"] == "completed"
            assert report["data"]["paper_trading"]["risk_profile"] == "LOW_RISK"

            latest_signal = (
                await db.execute(select(Signal).order_by(desc(Signal.created_at)).limit(1))
            ).scalar_one()
            latest_trade = (
                await db.execute(select(PaperTrade).order_by(desc(PaperTrade.created_at)).limit(1))
            ).scalar_one()
            latest_report = (
                await db.execute(select(Report).order_by(desc(Report.report_date)).limit(1))
            ).scalar_one()

            assert latest_signal.signal in {"BUY", "SELL", "HOLD", "AVOID"}
            assert latest_trade.risk_profile == "LOW_RISK"
            assert latest_report.minio_key.endswith(".json")


@pytest.mark.asyncio(loop_scope="session")
async def test_live_bad_quality_blocks_signal_generation():
    from market_ai.db.models import Asset, DataQualityCheck
    from market_ai.db.session import AsyncSessionLocal

    async with AsyncSessionLocal() as db:
        asset = (
            await db.execute(select(Asset).where(Asset.internal_symbol == "US_EQ_AAPL"))
        ).scalar_one()
        db.add(
            DataQualityCheck(
                asset_id=asset.id,
                check_date=datetime.now(timezone.utc),
                exchange="NYSE",
                status="stale",
                issues=[{"check": "stale_data", "severity": "error", "detail": "forced stale test"}],
            )
        )
        await db.commit()

    base_url = os.getenv("STOCKAI_API_BASE", "http://api:8000")
    async with httpx.AsyncClient(base_url=base_url, timeout=30.0) as client:
        resp = await client.post(
            "/api/v1/signals/generate",
            json={"symbol": "AAPL", "timeframe": "1d"},
        )
        assert resp.status_code == 409, resp.text
        assert resp.json()["detail"]["quality_status"] == "stale"
