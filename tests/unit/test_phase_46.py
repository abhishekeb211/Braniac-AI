import pandas as pd

from market_ai.data.training_audit import TrainingCacheAuditor
from market_ai.data.training_store import TrainingDataStore, canonicalize_timestamp_for_timeframe


def test_training_store_canonicalizes_daily_timestamp_on_save(tmp_path):
    store = TrainingDataStore(db_path=str(tmp_path / "training.db"))
    idx = pd.DatetimeIndex(
        [
            pd.Timestamp("2026-01-01T09:15:00Z"),
            pd.Timestamp("2026-01-01T15:30:00Z"),
        ]
    )
    df = pd.DataFrame(
        {
            "Open": [100.0, 101.0],
            "High": [102.0, 103.0],
            "Low": [99.0, 100.0],
            "Close": [101.0, 102.0],
            "Volume": [1000.0, 1100.0],
        },
        index=idx,
    )

    processed_rows = store.save_data("AAPL", "1d", df)
    cached = store.load_cached_data("AAPL", "1d")

    assert processed_rows == 2
    assert len(cached) == 1
    assert cached.index[0] == pd.Timestamp("2026-01-01T00:00:00Z")
    assert cached.iloc[0]["close"] == 102.0


def test_training_store_repairs_existing_duplicate_buckets(tmp_path):
    store = TrainingDataStore(db_path=str(tmp_path / "training.db"))
    conn = store.get_connection()
    conn.executemany(
        """
        INSERT INTO training_ohlcv (symbol, timeframe, timestamp, open, high, low, close, volume)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
        [
            ("AAPL", "1d", "2026-01-01T09:15:00+00:00", 100.0, 102.0, 99.0, 101.0, 1000.0),
            ("AAPL", "1d", "2026-01-01T15:30:00+00:00", 101.0, 103.0, 100.0, 102.0, 1100.0),
            ("AAPL", "1d", "2026-01-02T09:15:00+00:00", 102.0, 104.0, 101.0, 103.0, 1200.0),
        ],
    )
    conn.commit()
    conn.close()

    auditor = TrainingCacheAuditor(store, min_rows=1)
    before = auditor.audit("AAPL", "1d")
    repair = store.compact_timeframe_buckets("AAPL", "1d")
    after = auditor.audit("AAPL", "1d")
    cached = store.load_cached_data("AAPL", "1d")

    assert before.status == "failed"
    assert before.duplicate_timeframe_bucket_rows == 1
    assert repair["rows_before"] == 3
    assert repair["rows_after"] == 2
    assert repair["rows_removed"] == 1
    assert repair["duplicate_bucket_rows"] == 1
    assert after.status == "clean"
    assert after.duplicate_timeframe_bucket_rows == 0
    assert cached.index[0] == pd.Timestamp("2026-01-01T00:00:00Z")
    assert cached.iloc[0]["close"] == 102.0


def test_canonicalize_timestamp_for_intraday_bucket():
    bucket = canonicalize_timestamp_for_timeframe("2026-01-01T09:17:31+00:00", "5m")

    assert bucket == pd.Timestamp("2026-01-01T09:15:00Z")
