import pytest
import pandas as pd
import numpy as np
from market_ai.data.validation import validate_ohlcv_quality

def test_validate_ohlcv_invalid_price_range():
    """Verify high < low anomaly is successfully identified and returns INVALID status."""
    df = pd.DataFrame({
        "open": [100.0],
        "high": [90.0], # High < Low (anomaly)
        "low": [110.0],
        "close": [105.0],
        "volume": [1000.0]
    }, index=pd.date_range("2026-05-07", periods=1))
    
    res = validate_ohlcv_quality(df, symbol="RELIANCE")
    assert res["status"] == "INVALID"
    assert any("High < Low" in w for w in res["warnings"])
    assert res["error_count"] > 0

def test_validate_ohlcv_incomplete_session():
    """Verify NaN values inside candles are identified and returned as incomplete."""
    df = pd.DataFrame({
        "open": [100.0, np.nan, 101.0],
        "high": [105.0, 106.0, np.nan],
        "low": [95.0, 96.0, 94.0],
        "close": [102.0, 101.0, 100.0],
        "volume": [1000.0, 1500.0, 1200.0]
    }, index=pd.date_range("2026-05-07", periods=3))
    
    res = validate_ohlcv_quality(df, symbol="AAPL")
    assert res["status"] == "WARNING"
    assert any("Incomplete sessions" in w for w in res["warnings"])
    assert res["warning_count"] > 0

def test_validate_ohlcv_high_volume_spike():
    """Verify that a 12.5x volume spike triggers warning flags."""
    df = pd.DataFrame({
        "open": [100.0] * 5,
        "high": [105.0] * 5,
        "low": [95.0] * 5,
        "close": [102.0] * 5,
        "volume": [100.0, 100.0, 100.0, 100.0, 1250.0] # 12.5x volume spike on day 5
    }, index=pd.date_range("2026-05-07", periods=5))
    
    res = validate_ohlcv_quality(df, symbol="BTC")
    assert res["status"] == "WARNING"
    assert any("Abnormal Volume Spike" in w for w in res["warnings"])
    assert any("Ratio: 12.5x" in w for w in res["warnings"])

def test_validate_ohlcv_clean():
    """Verify standard healthy OHLCV returns CLEAN status."""
    df = pd.DataFrame({
        "open": [100.0, 101.0, 102.0],
        "high": [105.0, 106.0, 107.0],
        "low": [95.0, 96.0, 97.0],
        "close": [102.0, 103.0, 104.0],
        "volume": [1000.0, 1100.0, 1200.0]
    }, index=pd.date_range("2026-05-07", periods=3))
    
    res = validate_ohlcv_quality(df, symbol="AAPL")
    assert res["status"] == "CLEAN"
    assert len(res["warnings"]) == 0
    assert res["error_count"] == 0
    assert res["warning_count"] == 0
