from __future__ import annotations

from datetime import datetime, timezone

import pandas as pd
import pytest

from market_ai.storage.adapters.parquet_exporter import ParquetExporter


def test_parquet_roundtrip_preserves_schema_and_timestamp_fidelity(tmp_path):
    exporter = ParquetExporter()
    if not exporter.is_available():
        pytest.skip("No parquet engine available in the environment")

    frame = pd.DataFrame(
        [
            {"open": 10.0, "high": 11.0, "low": 9.5, "close": 10.5, "volume": 1000.0, "symbol": "AAPL"},
            {"open": 10.5, "high": 11.2, "low": 10.1, "close": 11.0, "volume": 1100.0, "symbol": "AAPL"},
        ],
        index=pd.DatetimeIndex(
            [
                datetime(2026, 5, 1, 14, 30, tzinfo=timezone.utc),
                datetime(2026, 5, 2, 14, 30, tzinfo=timezone.utc),
            ],
            name="time",
        ),
    )

    path = tmp_path / "aapl.parquet"
    written_path = exporter.write_frame(frame, path)
    restored = exporter.read_frame(written_path)

    pd.testing.assert_frame_equal(restored, frame)
    assert list(restored.columns) == list(frame.columns)
    assert restored.index.tz is not None
    assert restored.index.is_monotonic_increasing is True
