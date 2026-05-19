"""
Unit tests for automatic permanent inception-to-date timeframe bootstrapping.
"""

from __future__ import annotations

import os
from unittest.mock import MagicMock, patch
import pandas as pd
import pytest

from market_ai.data.training_store import TrainingDataStore, canonicalize_timestamp_for_timeframe
from services.worker.tasks.bootstrap_history import bootstrap_all_assets_from_inception


def test_canonicalize_10m_timestamp():
    """Verify 10m timestamp bucket floor alignment."""
    ts = pd.Timestamp("2026-05-14T12:07:30Z")
    canonical = canonicalize_timestamp_for_timeframe(ts, "10m")
    assert canonical == pd.Timestamp("2026-05-14T12:00:00Z")


@patch("market_ai.data.training_store.yf.Ticker")
def test_sync_from_api_inception_mode(mock_ticker, tmp_path):
    """Test sync_from_api in inception mode (days=0) correctly handles lookback and bridging."""
    db_file = str(tmp_path / "test_training.db")
    store = TrainingDataStore(db_path=db_file)

    # Setup mock ticker history return
    mock_history = MagicMock()
    dates = pd.date_range("2026-05-01", periods=10, freq="5min", tz="UTC")
    df_mock = pd.DataFrame({"Open": [100]*10, "High": [105]*10, "Low": [95]*10, "Close": [102]*10, "Volume": [1000]*10}, index=dates)
    mock_ticker.return_value.history.return_value = df_mock

    # Test 10m resampling sync
    rows = store.sync_from_api("AAPL", "10m", days=0)
    assert rows > 0

    # Test database persistence
    conn = store.get_connection()
    c = conn.cursor()
    c.execute("SELECT COUNT(*) FROM training_ohlcv WHERE symbol='AAPL' AND timeframe='10m'")
    count = c.fetchone()[0]
    conn.close()
    assert count > 0


@patch("services.worker.tasks.bootstrap_history.TrainingDataStore")
@patch("services.worker.tasks.bootstrap_history.ALL_ASSETS", [{"yahoo_symbol": "TEST_SYM"}])
def test_bootstrap_task_execution(mock_store, tmp_path):
    """Verify Celery bootstrap task successfully iterates assets and writes completion lock."""
    with patch("services.worker.tasks.bootstrap_history.Path") as mock_path:
        mock_lock = MagicMock()
        mock_path.return_value.__truediv__.return_value = mock_lock

        result = bootstrap_all_assets_from_inception()
        assert result["status"] == "completed"
        mock_lock.write_text.assert_called_once()
