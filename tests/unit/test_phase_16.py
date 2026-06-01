import pytest
import time
from unittest import mock
from datetime import datetime
from decimal import Decimal
from sqlalchemy.ext.asyncio import AsyncSession

from market_ai.db.models import OhlcvBar, TechnicalIndicator, Feature
from market_ai.features.feature_precalculator import build_wide_features, FeatureResult

@pytest.mark.asyncio
async def test_build_wide_features_success():
    """Verify wide features are correctly built from standard inputs and stored in features database table."""
    mock_db = mock.AsyncMock(spec=AsyncSession)
    mock_db.__aenter__.return_value = mock_db

    # Mock OHLCV bar
    mock_bar = mock.MagicMock(spec=OhlcvBar)
    mock_bar.close = Decimal("110.0")
    mock_bar.volume = Decimal("1000.0")
    
    mock_prev_bar = mock.MagicMock(spec=OhlcvBar)
    mock_prev_bar.volume = Decimal("500.0")

    # Mock indicators
    ind_sma50 = mock.MagicMock(spec=TechnicalIndicator)
    ind_sma50.name = "sma_50"
    ind_sma50.value = 100.0

    ind_sma200 = mock.MagicMock(spec=TechnicalIndicator)
    ind_sma200.name = "sma_200"
    ind_sma200.value = 100.0

    ind_bbupper = mock.MagicMock(spec=TechnicalIndicator)
    ind_bbupper.name = "bb_upper_20"
    ind_bbupper.value = 120.0

    ind_bblower = mock.MagicMock(spec=TechnicalIndicator)
    ind_bblower.name = "bb_lower_20"
    ind_bblower.value = 80.0

    ind_bbmid = mock.MagicMock(spec=TechnicalIndicator)
    ind_bbmid.name = "bb_mid_20"
    ind_bbmid.value = 100.0

    ind_rsi = mock.MagicMock(spec=TechnicalIndicator)
    ind_rsi.name = "rsi_14"
    ind_rsi.value = 65.0

    mock_bar_res = mock.MagicMock()
    mock_bar_res.scalar_one_or_none.return_value = mock_bar

    mock_prev_res = mock.MagicMock()
    mock_prev_res.scalar_one_or_none.return_value = mock_prev_bar

    mock_ind_res = mock.MagicMock()
    mock_ind_res.scalars.return_value.all.return_value = [
        ind_sma50, ind_sma200, ind_bbupper, ind_bblower, ind_bbmid, ind_rsi
    ]

    mock_exist_res = mock.MagicMock()
    mock_exist_res.scalar_one_or_none.return_value = None

    mock_db.execute.side_effect = [
        mock_bar_res,
        mock_prev_res,
        mock_ind_res,
        mock_exist_res,
        mock_exist_res,
        mock_exist_res,
        mock_exist_res,
        mock_exist_res
    ]

    date = datetime(2026, 5, 7)
    
    # Measure duration to assert low latency constraint
    start_time = time.perf_counter()
    res = await build_wide_features(mock_db, asset_id=4, date=date)
    duration = (time.perf_counter() - start_time) * 1000  # ms
    
    assert res.available is True
    assert pytest.approx(res.features["distance_to_sma50"]) == 0.1
    assert pytest.approx(res.features["distance_to_sma200"]) == 0.1
    assert pytest.approx(res.features["bollinger_bandwidth"]) == 0.4
    assert res.features["rsi_value"] == 65.0
    assert pytest.approx(res.features["volume_change_ratio"]) == 1.0
    
    assert duration < 500.0

@pytest.mark.asyncio
async def test_build_wide_features_missing_indicators():
    """Verify that feature precomputation is skipped if any required indicators are missing."""
    mock_db = mock.AsyncMock(spec=AsyncSession)
    mock_db.__aenter__.return_value = mock_db

    mock_bar = mock.MagicMock(spec=OhlcvBar)
    mock_bar.close = Decimal("110.0")
    
    mock_bar_res = mock.MagicMock()
    mock_bar_res.scalar_one_or_none.return_value = mock_bar

    mock_prev_res = mock.MagicMock()
    mock_prev_res.scalar_one_or_none.return_value = None

    ind_sma50 = mock.MagicMock(spec=TechnicalIndicator)
    ind_sma50.name = "sma_50"
    ind_sma50.value = 100.0

    mock_ind_res = mock.MagicMock()
    mock_ind_res.scalars.return_value.all.return_value = [ind_sma50]

    mock_db.execute.side_effect = [
        mock_bar_res,
        mock_prev_res,
        mock_ind_res
    ]

    res = await build_wide_features(mock_db, asset_id=4, date=datetime(2026, 5, 7))
    assert res.available is False
    assert "sma_200" in res.missing_indicators or len(res.missing_indicators) > 0
    mock_db.commit.assert_not_called()
