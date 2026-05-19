import pytest
import pandas as pd
import numpy as np
from market_ai.features.continuations import detect_continuations

def test_detect_continuations_symmetrical_triangle_success():
    """Verify that converging trendlines containing lower highs and higher lows are identified as a symmetrical triangle."""
    dates = pd.date_range("2026-05-01", periods=20)
    
    ohlcv = pd.DataFrame({
        "open": [100.0] * 20,
        "high": [100.0] * 20,
        "low": [90.0] * 20,
        "close": [95.0] * 20,
        "volume": [1000.0] * 20
    }, index=dates)

    swings = pd.DataFrame(index=dates)
    swings["swing_high"] = np.nan
    swings["swing_low"] = np.nan
    
    swings.at[dates[2], "swing_high"] = 120.0
    swings.at[dates[4], "swing_low"] = 80.0
    swings.at[dates[10], "swing_high"] = 110.0
    swings.at[dates[12], "swing_low"] = 90.0

    ohlcv.at[dates[15], "close"] = 115.0
    ohlcv.at[dates[15], "volume"] = 2500.0

    events = detect_continuations(ohlcv=ohlcv, swings=swings, symbol="MSFT")
    
    assert len(events) == 1
    event = events[0]
    assert event.pattern_type == "Symmetrical Triangle"
    assert event.status == "confirmed"
    assert event.confirmed_at == dates[15]

def test_detect_continuations_triangle_ignored_no_volume():
    """Verify breakout is NOT flagged if breakout candle volume does NOT exceed baseline volume average."""
    dates = pd.date_range("2026-05-01", periods=20)
    
    ohlcv = pd.DataFrame({
        "open": [100.0] * 20,
        "high": [100.0] * 20,
        "low": [90.0] * 20,
        "close": [95.0] * 20,
        "volume": [1000.0] * 20
    }, index=dates)

    swings = pd.DataFrame(index=dates)
    swings["swing_high"] = np.nan
    swings["swing_low"] = np.nan
    
    swings.at[dates[2], "swing_high"] = 120.0
    swings.at[dates[4], "swing_low"] = 80.0
    swings.at[dates[10], "swing_high"] = 110.0
    swings.at[dates[12], "swing_low"] = 90.0

    ohlcv.at[dates[15], "close"] = 115.0
    ohlcv.at[dates[15], "volume"] = 1000.0

    events = detect_continuations(ohlcv=ohlcv, swings=swings, symbol="MSFT")
    
    assert len(events) == 0

def test_detect_continuations_vertical_zero_division_guard():
    """Verify that vertical or zero-change price series don't crash calculations but return empty gracefully."""
    dates = pd.date_range("2026-05-01", periods=20)
    
    ohlcv = pd.DataFrame({
        "open": [100.0] * 20,
        "high": [100.0] * 20,
        "low": [100.0] * 20,
        "close": [100.0] * 20,
        "volume": [1000.0] * 20
    }, index=dates)

    swings = pd.DataFrame(index=dates)
    swings["swing_high"] = np.nan
    swings["swing_low"] = np.nan
    
    swings.at[dates[2], "swing_high"] = 100.0
    swings.at[dates[2], "swing_low"] = 100.0

    events = detect_continuations(ohlcv=ohlcv, swings=swings)
    
    assert isinstance(events, list)
