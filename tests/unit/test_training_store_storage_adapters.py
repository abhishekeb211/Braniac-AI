from __future__ import annotations

from pathlib import Path

import pandas as pd
import pytest

from market_ai.data.training_store import TrainingDataStore


class _FakeParquetExporter:
    def __init__(self) -> None:
        self.write_calls: list[tuple[pd.DataFrame, Path]] = []
        self.read_calls: list[Path] = []

    def is_available(self) -> bool:
        return True

    def write_frame(self, frame: pd.DataFrame, target: Path) -> Path:
        self.write_calls.append((frame.copy(), Path(target)))
        Path(target).parent.mkdir(parents=True, exist_ok=True)
        Path(target).touch()
        return Path(target)

    def read_frame(self, target: Path) -> pd.DataFrame:
        self.read_calls.append(Path(target))
        return pd.DataFrame(
            {"open": [1.0], "high": [2.0], "low": [0.5], "close": [1.5], "volume": [10.0]},
            index=pd.DatetimeIndex([pd.Timestamp("2026-01-01T00:00:00Z")], name="time"),
        )


class _UnavailableDuckDBAdapter:
    def require_available(self) -> None:
        raise RuntimeError("duckdb adapter unavailable")


def test_training_store_can_export_parquet_snapshot_via_adapter(tmp_path):
    fake_exporter = _FakeParquetExporter()
    store = TrainingDataStore(db_path=str(tmp_path / "training.db"), parquet_exporter=fake_exporter)

    frame = pd.DataFrame(
        {
            "open": [10.0],
            "high": [11.0],
            "low": [9.0],
            "close": [10.5],
            "volume": [1000.0],
        },
        index=pd.DatetimeIndex([pd.Timestamp("2026-01-01T00:00:00Z")], name="time"),
    )

    target = tmp_path / "snapshots" / "aapl.parquet"
    result = store.export_parquet_snapshot(frame, target)

    assert result == target
    assert len(fake_exporter.write_calls) == 1
    written_frame, written_target = fake_exporter.write_calls[0]
    assert written_target == target
    pd.testing.assert_frame_equal(written_frame, frame)


def test_training_store_duckdb_snapshot_is_fail_closed_when_unavailable(tmp_path):
    store = TrainingDataStore(db_path=str(tmp_path / "training.db"), duckdb_adapter=_UnavailableDuckDBAdapter())

    frame = pd.DataFrame(
        {
            "open": [10.0],
            "high": [11.0],
            "low": [9.0],
            "close": [10.5],
            "volume": [1000.0],
        },
        index=pd.DatetimeIndex([pd.Timestamp("2026-01-01T00:00:00Z")], name="time"),
    )

    with pytest.raises(RuntimeError, match="duckdb adapter unavailable"):
        store.export_duckdb_snapshot("training_snapshot", frame)
