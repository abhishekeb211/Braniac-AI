import pytest
from unittest import mock
from datetime import datetime, timedelta
from sqlalchemy.ext.asyncio import AsyncSession
import pandas as pd

from market_ai.data.actions.backfill import backfill_ohlcv_range

@pytest.mark.asyncio
async def test_backfill_ohlcv_range_future_start_blocked():
    """Verify that specifying a future start date raises a ValueError and blocks execution."""
    future_date = datetime.now() + timedelta(days=10)
    with pytest.raises(ValueError) as exc:
        await backfill_ohlcv_range("US_EQ_AAPL", future_date, future_date)
    assert "Backfill range blocked" in str(exc.value)

@pytest.mark.asyncio
async def test_backfill_ohlcv_range_missing_asset_registry():
    """Verify that providing an unregistered symbol gracefully returns 0 bars loaded."""
    res = await backfill_ohlcv_range("UNKNOWN_SYM", datetime(2025, 1, 1), datetime(2025, 1, 10))
    assert res == 0

@pytest.mark.asyncio
async def test_backfill_ohlcv_range_success():
    """Verify successful backfill execution flow and mock-database record commits."""
    mock_asset = mock.MagicMock()
    mock_asset.id = 42
    
    mock_db = mock.AsyncMock(spec=AsyncSession)
    mock_db.__aenter__.return_value = mock_db # Set the __aenter__ return value to mock_db itself
    
    mock_result = mock.MagicMock()
    mock_result.scalar_one_or_none.return_value = mock_asset
    mock_result.rowcount = 2
    mock_db.execute.return_value = mock_result
    
    # Mock source router fetcher
    mock_df = pd.DataFrame(
        [
            {"open": 100.0, "high": 105.0, "low": 98.0, "close": 102.0, "volume": 1000.0},
            {"open": 102.0, "high": 107.0, "low": 101.0, "close": 106.0, "volume": 1500.0}
        ],
        index=[pd.Timestamp("2025-01-02"), pd.Timestamp("2025-01-03")]
    )
    
    with mock.patch("market_ai.data.actions.backfill.AsyncSessionLocal", return_value=mock_db), \
         mock.patch("market_ai.data.sources.source_router.fetch_ohlcv", return_value=(mock_df, "yfinance")):
         
        # Run range backfiller
        loaded = await backfill_ohlcv_range("US_EQ_AAPL", datetime(2025, 1, 1), datetime(2025, 1, 5))
        
        assert loaded == 2
        mock_db.commit.assert_called_once()

@pytest.mark.asyncio
async def test_backfill_duplicate_bars_ignored():
    """Verify that duplicate bars are safely ignored via SQL ON CONFLICT statements."""
    mock_asset = mock.MagicMock()
    mock_asset.id = 42
    
    mock_db = mock.AsyncMock(spec=AsyncSession)
    mock_db.__aenter__.return_value = mock_db # Set the __aenter__ return value to mock_db itself
    
    mock_result = mock.MagicMock()
    mock_result.scalar_one_or_none.return_value = mock_asset
    mock_result.rowcount = 0  # Simulate 0 rows inserted because they were duplicates
    mock_db.execute.return_value = mock_result
    
    mock_df = pd.DataFrame(
        [{"open": 100.0, "high": 105.0, "low": 98.0, "close": 102.0, "volume": 1000.0}],
        index=[pd.Timestamp("2025-01-02")]
    )
    
    with mock.patch("market_ai.data.actions.backfill.AsyncSessionLocal", return_value=mock_db), \
         mock.patch("market_ai.data.sources.source_router.fetch_ohlcv", return_value=(mock_df, "yfinance")):
         
        loaded = await backfill_ohlcv_range("US_EQ_AAPL", datetime(2025, 1, 1), datetime(2025, 1, 5))
        assert loaded == 0  # 0 rows inserted because duplicate entries were ignored
        mock_db.commit.assert_called_once()
