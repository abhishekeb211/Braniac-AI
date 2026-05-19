import pytest
import pandas as pd
import numpy as np
from market_ai.features.candlestick_detectors import detect_single_candlestick

def test_detect_single_candlestick_hammer_success():
    """Verify that a mock hammer bar (long lower wick, small body, small upper wick) in a downtrend is detected."""
    dates = pd.date_range("2026-05-01", periods=14)
    df = pd.DataFrame({
        "open": [100.0]*7 + [92.0]*7,
        "high": [102.0]*7 + [92.2]*7,
        "low": [99.0]*7 + [85.0]*7,
        "close": [99.5]*7 + [91.0]*7,
        "volume": [1000.0]*14
    }, index=dates)

    patterns = detect_single_candlestick(df, symbol="AAPL")
    
    hammers = [p for p in patterns if p["pattern_type"] == "Hammer"]
    assert len(hammers) > 0
    assert hammers[0]["confidence"] == 0.90

def test_detect_single_candlestick_hammer_ignored_neutral():
    """Verify that hammer patterns detected in neutral consolidation phases are ignored by trend validation checks."""
    dates = pd.date_range("2026-05-01", periods=14)
    df = pd.DataFrame({
        "open": [100.0]*5 + [91.0]*8 + [92.0],
        "high": [101.0]*5 + [92.0]*8 + [92.2],
        "low": [99.0]*5 + [90.0]*8 + [85.0],
        "close": [100.0]*5 + [91.0]*9,
        "volume": [1000.0]*14
    }, index=dates)

    patterns = detect_single_candlestick(df, symbol="AAPL")
    
    hammers = [p for p in patterns if p["pattern_type"] == "Hammer"]
    assert len(hammers) == 0

def test_detect_single_candlestick_missing_column():
    """Verify that scanner raises ValueError when a required price column is missing."""
    df = pd.DataFrame({
        "open": [100.0, 101.0],
        "high": [102.0, 103.0],
        "low": [99.0, 98.0],
        "close": [101.0, 102.0]
    })
    
    with pytest.raises(ValueError) as exc_info:
        detect_single_candlestick(df, symbol="AAPL")
    assert "Missing price column: Volume." in str(exc_info.value)
