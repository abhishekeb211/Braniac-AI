import pytest
import pandas as pd
from market_ai.features.candlestick_multi_detectors import detect_multi_candlestick

def test_detect_multi_candlestick_bullish_engulfing():
    """Verify that a bullish engulfing pattern with a large secondary body swallowing a small primary body is detected."""
    dates = pd.date_range("2026-05-01", periods=3)
    df = pd.DataFrame({
        "open": [105.0, 100.0, 97.0],
        "high": [106.0, 101.0, 102.0],
        "low": [104.0, 97.0, 96.0],
        "close": [104.5, 98.0, 101.0],
        "volume": [800.0, 500.0, 1000.0]
    }, index=dates)

    patterns = detect_multi_candlestick(df, symbol="SBIN")
    
    engulfing = [p for p in patterns if p["pattern_type"] == "Bullish Engulfing"]
    assert len(engulfing) > 0
    assert engulfing[0]["confidence"] == 0.95

def test_detect_multi_candlestick_morning_star():
    """Confirm morning star checks verify middle candles contain small bodies located below adjacent bars."""
    dates = pd.date_range("2026-05-01", periods=3)
    df = pd.DataFrame({
        "open": [105.0, 97.0, 98.5],
        "high": [106.0, 98.0, 104.0],
        "low": [104.0, 95.5, 97.5],
        "close": [100.0, 96.5, 103.0],
        "volume": [1000.0, 1100.0, 1200.0]
    }, index=dates)

    patterns = detect_multi_candlestick(df, symbol="SBIN")
    
    morning_stars = [p for p in patterns if p["pattern_type"] == "Morning Star"]
    assert len(morning_stars) > 0
    assert morning_stars[0]["confidence"] == 0.95

def test_detect_multi_candlestick_too_few_rows():
    """Verify that multi-candlestick scanning fails when input dataframe is less than 3 rows."""
    df = pd.DataFrame({
        "open": [100.0, 101.0],
        "high": [102.0, 103.0],
        "low": [99.0, 98.0],
        "close": [101.0, 102.0],
        "volume": [1000.0, 1100.0]
    })
    
    with pytest.raises(ValueError) as exc_info:
        detect_multi_candlestick(df, symbol="SBIN")
    assert "Input dataframe contains too few rows (minimum 3)." in str(exc_info.value)
