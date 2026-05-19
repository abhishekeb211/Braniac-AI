import pytest
import pandas as pd
import numpy as np
from market_ai.features.volatility_oscillators import compute_rsi, compute_bollinger_bands, compute_macd

def test_compute_rsi_extreme_inputs():
    """Verify RSI boundaries (0 to 100) under extreme pricing (constant vs vertical rising)."""
    # Constant price -> RSI should be inside [0, 100]
    constant_prices = pd.Series([100.0] * 20, index=pd.date_range("2026-01-01", periods=20))
    rsi_const = compute_rsi(constant_prices, period=14, symbol="AAPL")
    assert rsi_const.dropna().between(0, 100).all()

    # Straight upward price -> RSI should go to 100
    rising_prices = pd.Series(range(1, 30), dtype=float, index=pd.date_range("2026-01-01", periods=29))
    rsi_rising = compute_rsi(rising_prices, period=14, symbol="AAPL")
    assert rsi_rising.dropna().max() <= 100.0
    assert rsi_rising.dropna().min() >= 0.0

def test_compute_rsi_insufficient_history():
    """Verify RSI returns NaNs if series length is less than lookback."""
    short_prices = pd.Series([10.0] * 5, index=pd.date_range("2026-01-01", periods=5))
    result = compute_rsi(short_prices, period=14, symbol="NVDA")
    assert result.isna().all()

def test_compute_bollinger_bands():
    """Verify Bollinger Bands calculate correct bounds and sizes."""
    prices = pd.Series([100.0] * 30, index=pd.date_range("2026-01-01", periods=30))
    bb = compute_bollinger_bands(prices, period=20, std_dev=2.0, symbol="NVDA")
    
    assert "bb_lower_20" in bb.columns
    assert "bb_mid_20" in bb.columns
    assert "bb_upper_20" in bb.columns
    
    # In a constant series, lower = mid = upper = 100.0 (since standard dev = 0)
    assert bb.dropna().iloc[0]["bb_mid_20"] == 100.0
    assert bb.dropna().iloc[0]["bb_lower_20"] == 100.0
    assert bb.dropna().iloc[0]["bb_upper_20"] == 100.0

def test_compute_macd():
    """Verify MACD calculations return correct column labels and dimensions."""
    prices = pd.Series([10.0] * 40, index=pd.date_range("2026-01-01", periods=40))
    macd_df = compute_macd(prices, fast=12, slow=26, signal=9, symbol="AAPL")
    
    assert "macd" in macd_df.columns
    assert "macd_signal" in macd_df.columns
    assert "macd_hist" in macd_df.columns
    assert len(macd_df) == 40
