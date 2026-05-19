import pytest
import pandas as pd
import numpy as np
from decimal import Decimal

from market_ai.db.models import PatternEvent
from market_ai.playbooks.setups import AnishStylePlaybooks, PowerOfStocksPlaybooks

def test_anish_double_bottom_setup():
    ohlcv = pd.DataFrame({
        "open": [100.0] * 5,
        "high": [105.0] * 5,
        "low": [95.0] * 5,
        "close": [102.0] * 5
    })
    p = PatternEvent(
        pattern_type="Double Bottom",
        neckline_price=Decimal("100.0"),
        invalidation_price=Decimal("95.0")
    )
    setup = AnishStylePlaybooks.evaluate_double_reversal(p, ohlcv)
    assert setup is not None
    assert setup["template_name"] == "anish_style_double bottom"
    assert setup["direction"] == "BUY"
    assert setup["entry_price"] == 102.0
    assert setup["stop_loss"] == 94.05 # 95 * 0.99
    assert setup["target_1"] > 102.0

def test_anish_triangle_breakout_setup():
    ohlcv = pd.DataFrame({
        "open": [100.0] * 5,
        "high": [105.0] * 5,
        "low": [95.0] * 5,
        "close": [102.0] * 5
    })
    p = PatternEvent(
        pattern_type="Ascending Triangle",
        neckline_price=Decimal("100.0"),
        invalidation_price=Decimal("96.0")
    )
    setup = AnishStylePlaybooks.evaluate_triangle_breakout(p, ohlcv)
    assert setup is not None
    assert setup["template_name"] == "anish_style_ascending triangle"
    assert setup["direction"] == "BUY"
    assert setup["stop_loss"] == 96.0

def test_power_of_stocks_5_ema_reversal():
    ohlcv = pd.DataFrame({
        "open": [100.0, 90.0, 96.0],
        "high": [102.0, 92.0, 98.0],
        "low": [98.0, 88.0, 94.0],
        "close": [99.0, 89.0, 97.0]
    })
    # Alert candle is index 1 (high=92, low=88, close=89)
    # If 5 EMA for alert candle is 95, then high < EMA is True
    # If last bar close is 97, which is > alert_high (92) -> triggers reversal
    ema_5 = pd.Series([101.0, 95.0, 96.0])
    setup = PowerOfStocksPlaybooks.detect_5_ema_reversal(ohlcv, ema_5)
    assert setup is not None
    assert setup["template_name"] == "5_ema_reversal"
    assert setup["direction"] == "BUY"
    assert setup["entry_price"] == 92.0
    assert setup["stop_loss"] == 88.0
    assert setup["target_1"] == 92.0 + 12.0 # 92 + (4*3)

def test_power_of_stocks_inside_bar_breakout():
    # Mother Bar at index 1: high=105, low=95
    # Inside Bar at index 2: high=102, low=97
    ohlcv = pd.DataFrame({
        "open": [100.0, 100.0, 100.0],
        "high": [100.0, 105.0, 102.0],
        "low": [100.0, 95.0, 97.0],
        "close": [100.0, 101.0, 101.0]
    })
    setup = PowerOfStocksPlaybooks.detect_inside_bar_breakout(ohlcv)
    assert setup is not None
    assert setup["template_name"] == "inside_bar_breakout"
    assert setup["entry_price"] == 105.0
    assert setup["stop_loss"] == 95.0

def test_power_of_stocks_traffic_light():
    # Bar 1 (bearish): open=100, close=96 (body size = 4)
    # Bar 2 (bullish): open=96, close=100 (body size = 4, opposite color, body_diff = 0)
    ohlcv = pd.DataFrame({
        "open": [100.0, 96.0],
        "high": [102.0, 101.0],
        "low": [95.0, 95.0],
        "close": [96.0, 100.0]
    })
    setup = PowerOfStocksPlaybooks.detect_traffic_light(ohlcv)
    assert setup is not None
    assert setup["template_name"] == "traffic_light"
    assert setup["entry_price"] == 102.0
    assert setup["stop_loss"] == 95.0
