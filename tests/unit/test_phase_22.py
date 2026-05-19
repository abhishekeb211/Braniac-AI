import pytest
import pandas as pd
import numpy as np
from market_ai.features.double_reversals import detect_double_reversals

def test_detect_double_reversals_double_top_forming():
    """Verify that a double top pattern containing two peaks at similar price levels is successfully detected."""
    dates = pd.date_range("2026-05-01", periods=10)
    
    ohlcv = pd.DataFrame({
        "open": [105.0] * 10,
        "high": [105.0] * 10,
        "low": [101.0] * 10,
        "close": [104.0] * 10,
        "volume": [1000.0] * 10
    }, index=dates)

    swings = pd.DataFrame(index=dates)
    swings["swing_high"] = np.nan
    swings["swing_low"] = np.nan
    
    swings.at[dates[2], "swing_high"] = 120.0
    swings.at[dates[4], "swing_low"] = 100.0
    swings.at[dates[6], "swing_high"] = 119.5
    
    ohlcv.at[dates[7], "high"] = 105.0
    ohlcv.at[dates[7], "close"] = 102.0
    ohlcv.at[dates[8], "high"] = 105.0
    ohlcv.at[dates[8], "close"] = 102.0
    ohlcv.at[dates[9], "high"] = 105.0
    ohlcv.at[dates[9], "close"] = 102.0

    events = detect_double_reversals(asset_id=12, ohlcv=ohlcv, swings=swings, tolerance_pct=0.015)
    
    assert len(events) == 1
    event = events[0]
    assert event.pattern_type == "Double Top"
    assert event.status == "forming"
    assert float(event.neckline_price) == 100.0
    assert float(event.target_price) == 80.25

def test_detect_double_reversals_double_top_invalidated():
    """Confirm pattern invalidation is triggered if prices exceed invalidation limits before breakout confirmation."""
    dates = pd.date_range("2026-05-01", periods=10)
    
    ohlcv = pd.DataFrame({
        "open": [105.0] * 10,
        "high": [105.0] * 10,
        "low": [101.0] * 10,
        "close": [104.0] * 10,
        "volume": [1000.0] * 10
    }, index=dates)

    swings = pd.DataFrame(index=dates)
    swings["swing_high"] = np.nan
    swings["swing_low"] = np.nan
    
    swings.at[dates[2], "swing_high"] = 120.0
    swings.at[dates[4], "swing_low"] = 100.0
    swings.at[dates[6], "swing_high"] = 119.5
    
    ohlcv.at[dates[7], "high"] = 105.0
    ohlcv.at[dates[8], "high"] = 125.0
    ohlcv.at[dates[8], "close"] = 123.0

    events = detect_double_reversals(asset_id=12, ohlcv=ohlcv, swings=swings, tolerance_pct=0.015)
    
    assert len(events) == 1
    assert events[0].status == "invalidated"
    assert events[0].invalidated_at == dates[8]

def test_detect_double_reversals_inconsistent_format():
    """Verify that mismatching dimensions raise ValueError and log an error."""
    dates1 = pd.date_range("2026-05-01", periods=5)
    dates2 = pd.date_range("2026-05-01", periods=6)
    
    ohlcv = pd.DataFrame(index=dates1)
    swings = pd.DataFrame(index=dates2)
    
    with pytest.raises(ValueError) as exc_info:
        detect_double_reversals(asset_id=12, ohlcv=ohlcv, swings=swings)
    assert "Inconsistent timeseries data format on input." in str(exc_info.value)
