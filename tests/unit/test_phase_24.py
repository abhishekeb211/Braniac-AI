import pytest
import pandas as pd
import numpy as np
from market_ai.features.advanced_patterns import detect_advanced_patterns

def test_detect_advanced_patterns_head_and_shoulders_forming():
    """Verify H&S validation checks: confirm shoulders are located at similar heights and below the middle head."""
    dates = pd.date_range("2026-05-01", periods=15)
    
    ohlcv = pd.DataFrame({
        "open": [100.0] * 15,
        "high": [100.0] * 15,
        "low": [95.0] * 15,
        "close": [98.0] * 15,
        "volume": [1000.0] * 15
    }, index=dates)

    swings = pd.DataFrame(index=dates)
    swings["swing_high"] = np.nan
    swings["swing_low"] = np.nan
    
    swings.at[dates[2], "swing_high"] = 110.0
    swings.at[dates[4], "swing_low"] = 90.0
    swings.at[dates[6], "swing_high"] = 120.0
    swings.at[dates[8], "swing_low"] = 90.0
    swings.at[dates[10], "swing_high"] = 109.0

    ohlcv.at[dates[11], "close"] = 95.0
    ohlcv.at[dates[12], "close"] = 95.0
    ohlcv.at[dates[13], "close"] = 95.0
    ohlcv.at[dates[14], "close"] = 95.0

    events = detect_advanced_patterns(ohlcv=ohlcv, swings=swings, symbol="AAPL")
    
    assert len(events) == 1
    event = events[0]
    assert event.pattern_type == "Head and Shoulders"
    assert event.status == "forming"
    assert float(event.neckline_price) == 90.0
    assert float(event.invalidation_price) == 120.0
    assert event.geometry["symmetry_rating"] == "99%"

def test_detect_advanced_patterns_head_and_shoulders_invalidated():
    """Confirm pattern invalidation is triggered if prices breach levels in the wrong direction."""
    dates = pd.date_range("2026-05-01", periods=15)
    
    ohlcv = pd.DataFrame({
        "open": [100.0] * 15,
        "high": [100.0] * 15,
        "low": [95.0] * 15,
        "close": [98.0] * 15,
        "volume": [1000.0] * 15
    }, index=dates)

    swings = pd.DataFrame(index=dates)
    swings["swing_high"] = np.nan
    swings["swing_low"] = np.nan
    
    swings.at[dates[2], "swing_high"] = 110.0
    swings.at[dates[4], "swing_low"] = 90.0
    swings.at[dates[6], "swing_high"] = 120.0
    swings.at[dates[8], "swing_low"] = 90.0
    swings.at[dates[10], "swing_high"] = 109.0

    ohlcv.at[dates[11], "close"] = 125.0

    events = detect_advanced_patterns(ohlcv=ohlcv, swings=swings, symbol="AAPL")
    
    assert len(events) == 1
    assert events[0].status == "invalidated"
    assert events[0].invalidated_at == dates[11]

def test_detect_advanced_patterns_calculations_failed_exception():
    """Verify that exception logger outputs correctly if computations raise error."""
    ohlcv = pd.DataFrame({"close": ["invalid"] * 12})
    swings = pd.DataFrame({
        "swing_high": [100.0] * 5 + [np.nan] * 7,
        "swing_low": [np.nan] * 12
    })
    
    with pytest.raises(ValueError) as exc_info:
        detect_advanced_patterns(ohlcv=ohlcv, swings=swings)
    assert "calculations failed" in str(exc_info.value)
