import pytest
import pandas as pd
import numpy as np
from market_ai.features.moving_averages import compute_moving_averages

def test_compute_moving_averages_constant_sma():
    """Verify SMA of constant series returns the constant value."""
    prices = pd.Series([10.0] * 10, index=pd.date_range("2026-01-01", periods=10))
    result = compute_moving_averages(prices, period=5, exponential=False, symbol="AAPL")
    
    # First 4 values should be NaN due to lookback window
    assert result.iloc[0:4].isna().all()
    # The remaining values should be exactly 10.0
    assert (result.iloc[4:] == 10.0).all()
    assert result.name == "sma_5"

def test_compute_moving_averages_constant_ema():
    """Verify EMA of constant series returns the constant value."""
    prices = pd.Series([100.0] * 10, index=pd.date_range("2026-01-01", periods=10))
    result = compute_moving_averages(prices, period=3, exponential=True, symbol="AAPL")
    
    assert (result == 100.0).all()
    assert result.name == "ema_3"

def test_compute_moving_averages_insufficient_history():
    """Verify NaN values are returned if series is shorter than the period."""
    prices = pd.Series([100.0] * 5, index=pd.date_range("2026-01-01", periods=5))
    result = compute_moving_averages(prices, period=10, exponential=False, symbol="MATIC")
    
    assert result.isna().all()
    assert len(result) == 5
    assert result.name == "sma_10"
