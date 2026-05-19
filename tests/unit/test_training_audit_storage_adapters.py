from __future__ import annotations

from datetime import datetime, timezone

import pandas as pd

from market_ai.data.training_audit import TrainingCacheAuditor
from market_ai.data.training_store import TrainingDataStore


class _SnapshotStore(TrainingDataStore):
    def __init__(self, frame: pd.DataFrame):
        self._frame = frame
        self.parquet_calls: list[str] = []
        self.duckdb_calls: list[str] = []

    def load_cached_data(self, symbol: str, timeframe: str, start_date: str = None, end_date: str = None) -> pd.DataFrame:
        return self._frame

    def import_parquet_snapshot(self, snapshot_path: str) -> pd.DataFrame:
        self.parquet_calls.append(snapshot_path)
        return self._frame

    def import_duckdb_snapshot(self, table_name: str) -> pd.DataFrame:
        self.duckdb_calls.append(table_name)
        return self._frame


def _clean_frame() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "open": [100.0, 101.0],
            "high": [102.0, 103.0],
            "low": [99.0, 100.0],
            "close": [101.0, 102.0],
            "volume": [1000.0, 1100.0],
        },
        index=pd.DatetimeIndex(
            [
                pd.Timestamp("2026-01-01T00:00:00Z"),
                pd.Timestamp("2026-01-02T00:00:00Z"),
            ],
            name="time",
        ),
    )


def test_training_audit_default_path_remains_unchanged():
    frame = _clean_frame()
    store = _SnapshotStore(frame)
    auditor = TrainingCacheAuditor(store, min_rows=1)

    report = auditor.audit("AAPL", "1d")

    assert report.status == "clean"
    assert report.ready_for_training is True
    assert store.parquet_calls == []
    assert store.duckdb_calls == []


def test_training_audit_can_audit_parquet_snapshot_via_adapter_seam():
    frame = _clean_frame()
    store = _SnapshotStore(frame)
    auditor = TrainingCacheAuditor(store, min_rows=1)

    report = auditor.audit_parquet_snapshot("AAPL", "1d", "snapshots/aapl.parquet", now=datetime(2026, 1, 5, tzinfo=timezone.utc))

    assert report.status == "clean"
    assert report.ready_for_training is True
    assert store.parquet_calls == ["snapshots/aapl.parquet"]


def test_training_audit_can_audit_duckdb_snapshot_via_adapter_seam():
    frame = _clean_frame()
    store = _SnapshotStore(frame)
    auditor = TrainingCacheAuditor(store, min_rows=1)

    report = auditor.audit_duckdb_snapshot("AAPL", "1d", "training_snapshot", now=datetime(2026, 1, 5, tzinfo=timezone.utc))

    assert report.status == "clean"
    assert report.ready_for_training is True
    assert store.duckdb_calls == ["training_snapshot"]
