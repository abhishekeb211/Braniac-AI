from datetime import datetime, timezone

import pandas as pd

from market_ai.data.training_audit import TrainingCacheAuditor, summarize_reports
from market_ai.data.training_store import TrainingDataStore


def _ohlcv_frame(index, *, high=102.0, low=99.0, volume=1000.0):
    return pd.DataFrame(
        {
            "Open": [100.0] * len(index),
            "High": [high] * len(index),
            "Low": [low] * len(index),
            "Close": [101.0] * len(index),
            "Volume": [volume] * len(index),
        },
        index=index,
    )


def test_training_cache_audit_clean_ready_report(tmp_path):
    store = TrainingDataStore(db_path=str(tmp_path / "training.db"))
    idx = pd.date_range("2026-01-01", periods=12, freq="1D", tz="UTC")
    store.save_data("AAPL", "1d", _ohlcv_frame(idx))

    auditor = TrainingCacheAuditor(store, min_rows=10)
    report = auditor.audit("AAPL", "1d")

    assert report.status == "clean"
    assert report.ready_for_training is True
    assert report.rows == 12
    assert report.invalid_ohlc_rows == 0
    assert report.gap_count == 0
    assert report.reasons == []


def test_training_cache_audit_blocks_invalid_ohlc_rows(tmp_path):
    store = TrainingDataStore(db_path=str(tmp_path / "training.db"))
    idx = pd.date_range("2026-01-01", periods=8, freq="1D", tz="UTC")
    store.save_data("AAPL", "1d", _ohlcv_frame(idx, high=99.5))

    auditor = TrainingCacheAuditor(store, min_rows=5)
    report = auditor.audit("AAPL", "1d")

    assert report.status == "failed"
    assert report.ready_for_training is False
    assert report.invalid_ohlc_rows == 8
    assert "invalid_ohlc_rows:8" in report.reasons


def test_training_cache_audit_detects_stale_cache(tmp_path):
    store = TrainingDataStore(db_path=str(tmp_path / "training.db"))
    idx = pd.date_range("2026-01-01", periods=8, freq="1D", tz="UTC")
    store.save_data("AAPL", "1d", _ohlcv_frame(idx))

    auditor = TrainingCacheAuditor(store, min_rows=5, max_stale_days=5)
    report = auditor.audit(
        "AAPL",
        "1d",
        now=datetime(2026, 1, 20, tzinfo=timezone.utc),
    )

    assert report.status == "stale"
    assert report.ready_for_training is False
    assert report.stale_days == 12.0
    assert report.reasons == ["stale_cache_days:12.00>5.00"]


def test_training_cache_audit_blocks_duplicate_timeframe_buckets(tmp_path):
    store = TrainingDataStore(db_path=str(tmp_path / "training.db"))
    timestamps = [
        "2026-01-01T09:15:00+00:00",
        "2026-01-01T15:30:00+00:00",
        "2026-01-02T09:15:00+00:00",
        "2026-01-03T09:15:00+00:00",
        "2026-01-04T09:15:00+00:00",
    ]
    conn = store.get_connection()
    conn.executemany(
        """
        INSERT INTO training_ohlcv (symbol, timeframe, timestamp, open, high, low, close, volume)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
        [
            ("AAPL", "1d", timestamp, 100.0, 102.0, 99.0, 101.0, 1000.0)
            for timestamp in timestamps
        ],
    )
    conn.commit()
    conn.close()

    auditor = TrainingCacheAuditor(store, min_rows=5)
    report = auditor.audit("AAPL", "1d")

    assert report.status == "failed"
    assert report.ready_for_training is False
    assert report.duplicate_timeframe_bucket_rows == 1
    assert "duplicate_timeframe_bucket_rows:1" in report.reasons


def test_training_cache_audit_many_summary_counts_blocked_results(tmp_path):
    store = TrainingDataStore(db_path=str(tmp_path / "training.db"))
    idx = pd.date_range("2026-01-01", periods=6, freq="1D", tz="UTC")
    store.save_data("AAPL", "1d", _ohlcv_frame(idx))

    auditor = TrainingCacheAuditor(store, min_rows=5)
    reports = auditor.audit_many(["AAPL", "MSFT"], ["1d"])
    summary = summarize_reports(reports)

    assert summary["total_reports"] == 2
    assert summary["ready_for_training"] == 1
    assert summary["blocked"] == 1
    assert summary["by_status"] == {"clean": 1, "failed": 1}
