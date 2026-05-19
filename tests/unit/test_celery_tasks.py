"""
Unit tests — Celery task modules.

Skipped automatically when celery is not installed (Docker-only dependency).

Strategy
────────
All tasks are tested without a live broker, worker, or database.
- Task *registration*   : assert the task name is registered in the Celery app
- Task *import*         : importing each module must not raise
- Task *schedule*       : beat_schedule has correct entries and task names
- Task *internals*      : async batch helpers tested with a fully mocked
  AsyncSession — no asyncpg / PostgreSQL required

Fixtures patch at the highest practical level:
  - ``AsyncSessionLocal`` → async context manager yielding a mock session
  - ``source_router.fetch_ohlcv`` → returns empty DataFrame (no network)
  - DB execute() → returns empty scalars
"""

from __future__ import annotations

import importlib
from unittest.mock import AsyncMock, MagicMock, patch

import pandas as pd
import pytest

# ── Celery guard — must be first executable statement ────────────────────────
pytest.importorskip("celery", reason="celery not installed — skipping Celery task tests")


# ── helpers ───────────────────────────────────────────────────────────────────

def _make_mock_session() -> AsyncMock:
    session = AsyncMock()

    scalars = MagicMock()
    scalars.all.return_value = []
    scalars.first.return_value = None
    scalars.one_or_none.return_value = None

    result = MagicMock()
    result.scalars.return_value = scalars
    result.scalar_one_or_none.return_value = None
    result.rowcount = 0

    session.execute.return_value = result
    session.scalar.return_value = None
    session.get.return_value = None
    return session


class _MockSessionCtx:
    def __init__(self, session: AsyncMock):
        self._session = session

    async def __aenter__(self) -> AsyncMock:
        return self._session

    async def __aexit__(self, *args):
        pass


def _patch_session(target: str, session: AsyncMock):
    return patch(
        target,
        return_value=_MockSessionCtx(session),
    )


def _empty_df() -> pd.DataFrame:
    return pd.DataFrame()


# ── Celery app / beat schedule ────────────────────────────────────────────────

class TestCeleryAppRegistration:
    """Beat schedule and task inclusion are complete."""

    def test_beat_schedule_has_us_equities_task(self):
        from services.worker.celery_app import app
        assert "ingest-us-equities-daily" in app.conf.beat_schedule

    def test_beat_schedule_has_india_equities_task(self):
        from services.worker.celery_app import app
        assert "ingest-india-equities-daily" in app.conf.beat_schedule

    def test_beat_schedule_has_crypto_task(self):
        from services.worker.celery_app import app
        assert "ingest-crypto-4h" in app.conf.beat_schedule

    def test_beat_schedule_has_validate_india_eod(self):
        from services.worker.celery_app import app
        assert "validate-india-eod-daily" in app.conf.beat_schedule

    def test_beat_schedule_has_drift_check(self):
        from services.worker.celery_app import app
        assert "check-feature-drift-daily" in app.conf.beat_schedule

    def test_all_five_task_modules_included(self):
        from services.worker.celery_app import app
        include = app.conf.include
        assert any("ingest_us_equities"     in m for m in include)
        assert any("ingest_indian_equities" in m for m in include)
        assert any("ingest_crypto"          in m for m in include)
        assert any("validate_india_eod"     in m for m in include)
        assert any("check_drift"            in m for m in include)

    def test_beat_schedule_task_names_are_strings(self):
        from services.worker.celery_app import app
        for key, entry in app.conf.beat_schedule.items():
            assert isinstance(entry["task"], str), f"task name for '{key}' must be a string"


# ── Task import smoke tests ───────────────────────────────────────────────────

class TestTaskImports:
    def test_import_ingest_us_equities(self):
        importlib.import_module("services.worker.tasks.ingest_us_equities")

    def test_import_ingest_indian_equities(self):
        importlib.import_module("services.worker.tasks.ingest_indian_equities")

    def test_import_ingest_crypto(self):
        importlib.import_module("services.worker.tasks.ingest_crypto")

    def test_import_validate_india_eod(self):
        importlib.import_module("services.worker.tasks.validate_india_eod")

    def test_import_check_drift(self):
        importlib.import_module("services.worker.tasks.check_drift")


# ── Task name registration ────────────────────────────────────────────────────

class TestTaskNames:
    def test_ingest_us_equities_task_registered(self):
        from services.worker.celery_app import app
        assert "services.worker.tasks.ingest_us_equities.ingest_all_us_equities" in app.tasks

    def test_ingest_india_equities_task_registered(self):
        from services.worker.celery_app import app
        assert "services.worker.tasks.ingest_indian_equities.ingest_all_india_equities" in app.tasks

    def test_ingest_crypto_task_registered(self):
        from services.worker.celery_app import app
        assert "services.worker.tasks.ingest_crypto.ingest_all_crypto" in app.tasks

    def test_validate_india_eod_task_registered(self):
        from services.worker.celery_app import app
        assert "services.worker.tasks.validate_india_eod.validate_india_eod" in app.tasks

    def test_check_drift_task_registered(self):
        from services.worker.celery_app import app
        assert "services.worker.tasks.check_drift.run_drift_check" in app.tasks


# ── Async batch helpers — no DB, no network ──────────────────────────────────

class TestIngestUSBatch:
    async def test_skips_gracefully_when_asset_not_in_db(self):
        from services.worker.tasks.ingest_us_equities import _ingest_us_batch

        session = _make_mock_session()
        with _patch_session("services.worker.tasks.ingest_us_equities.AsyncSessionLocal", session):
            with patch(
                "services.worker.tasks.ingest_us_equities.source_router.fetch_ohlcv",
                return_value=(_empty_df(), "yfinance"),
            ), patch(
                "services.worker.tasks.ingest_us_equities.is_trading_day",
                return_value=True,
            ):
                await _ingest_us_batch()

        assert session.execute.call_count >= 1


class TestIngestIndiaBatch:
    async def test_skips_gracefully_when_asset_not_in_db(self):
        from services.worker.tasks.ingest_indian_equities import _ingest_india_batch

        session = _make_mock_session()
        with _patch_session("services.worker.tasks.ingest_indian_equities.AsyncSessionLocal", session):
            with patch(
                "services.worker.tasks.ingest_indian_equities.source_router.fetch_ohlcv",
                return_value=(_empty_df(), "yfinance"),
            ), patch(
                "services.worker.tasks.ingest_indian_equities.is_trading_day",
                return_value=True,
            ):
                await _ingest_india_batch()

        assert session.execute.call_count >= 1


class TestCheckDriftBatch:
    async def test_completes_with_empty_asset_list(self):
        from services.worker.tasks.check_drift import _run_drift_check_async

        session = _make_mock_session()
        with _patch_session("market_ai.db.session.AsyncSessionLocal", session):
            await _run_drift_check_async()

        session.commit.assert_called_once()
