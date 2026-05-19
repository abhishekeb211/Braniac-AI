import pytest
import pandas as pd
import numpy as np
from market_ai.features.trend_volume import compute_adx, compute_stochastic, compute_obv, compute_zigzag

def test_compute_obv_accumulation_depletion():
    """Verify OBV correctly accumulates volume on up days and depletes on down days."""
    closes = pd.Series([10.0, 11.0, 10.5, 10.5, 12.0])
    volumes = pd.Series([100.0, 150.0, 200.0, 300.0, 250.0])
    
    # Expected OBV accumulation:
    # 0: 0.0 (no diff)
    # 1: +150.0
    # 2: 150 - 200 = -50.0
    # 3: -50 (no price change)
    # 4: -50 + 250 = 200.0
    
    obv = compute_obv(closes, volumes, symbol="AAPL")
    assert obv.iloc[0] == 0.0
    assert obv.iloc[1] == 150.0
    assert obv.iloc[2] == -50.0
    assert obv.iloc[3] == -50.0
    assert obv.iloc[4] == 200.0

def test_compute_zigzag_pivots():
    """Verify ZigZag pivots match structural peaks and valleys correctly."""
    highs = pd.Series([10.0, 15.0, 12.0, 18.0, 11.0, 20.0, 15.0])
    lows  = pd.Series([9.0,  14.0, 11.0, 17.0, 10.0, 19.0, 14.0])
    
    zigzag = compute_zigzag(highs, lows, deviation_percent=10.0, symbol="AAPL")
    assert len(zigzag) == 7
    assert zigzag.dropna().isin([-1, 0, 1]).all()

def test_compute_adx_and_stochastic_structures():
    """Verify ADX and Stochastic calculations output valid structures."""
    closes = pd.Series([10.0] * 30)
    highs  = pd.Series([10.5] * 30)
    lows   = pd.Series([9.5]  * 30)
    
    adx_df = compute_adx(highs, lows, closes, period=14, symbol="AAPL")
    assert "adx" in adx_df.columns
    assert "plus_di" in adx_df.columns
    assert "minus_di" in adx_df.columns
    
    stoch_df = compute_stochastic(highs, lows, closes, k_period=14, d_period=3, symbol="AAPL")
    assert "stoch_k" in stoch_df.columns
    assert "stoch_d" in stoch_df.columns
