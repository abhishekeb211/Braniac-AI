import pytest
import pandas as pd
import numpy as np
from market_ai.features.swing_detector import detect_swing_points

def test_detect_swing_points_success():
    """Verify that localized extreme swing points are correctly identified and filter minor noise."""
    dates = pd.date_range("2026-05-01", periods=25)
    highs = [100.0] * 25
    lows = [95.0] * 25
    closes = [98.0] * 25
    opens = [97.0] * 25

    highs[15] = 120.0
    lows[15] = 110.0
    closes[15] = 115.0

    df = pd.DataFrame({
        "open": opens,
        "high": highs,
        "low": lows,
        "close": closes,
        "volume": [1000.0] * 25
    }, index=dates)

    res = detect_swing_points(df, window=5, atr_factor=1.5)

    assert not pd.isna(res["swing_high"].iloc[15])
    assert res["swing_high"].iloc[15] == 120.0
    assert res["status"].iloc[15] == "confirmed"

def test_detect_swing_points_forming_look_ahead_safety():
    """Verify look-ahead safety: confirm latest swing points close to the end are flagged as 'forming'."""
    dates = pd.date_range("2026-05-01", periods=20)
    highs = [100.0] * 20
    lows = [95.0] * 20
    closes = [98.0] * 20
    opens = [97.0] * 20

    highs[16] = 120.0
    lows[16] = 110.0
    closes[16] = 115.0

    df = pd.DataFrame({
        "open": opens,
        "high": highs,
        "low": lows,
        "close": closes,
        "volume": [1000.0] * 20
    }, index=dates)

    res = detect_swing_points(df, window=3, atr_factor=1.0)

    assert not pd.isna(res["swing_high"].iloc[16])
    assert res["status"].iloc[16] == "forming"

def test_detect_swing_points_missing_atr():
    """Verify that ValueError is raised if the input series is too short to compute ATR."""
    df = pd.DataFrame({
        "open": [100.0, 101.0],
        "high": [102.0, 103.0],
        "low": [99.0, 98.0],
        "close": [101.0, 102.0],
        "volume": [1000.0, 1100.0]
    })
    
    with pytest.raises(ValueError) as exc_info:
        detect_swing_points(df)
    assert "requires ATR indicators" in str(exc_info.value)
