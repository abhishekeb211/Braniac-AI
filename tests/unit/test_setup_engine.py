"""
Unit tests for the trading setup engine.
"""

import pytest
from datetime import datetime, timezone, timedelta
from unittest.mock import AsyncMock, MagicMock

from market_ai.db.models import Asset, OhlcvBar, TechnicalIndicator, PatternEvent, TradingSetup
from market_ai.strategies.setup_engine import SetupEngine

@pytest.mark.asyncio
async def test_evaluate_checklist_super_setup():
    db_session = AsyncMock()
    engine = SetupEngine(db_session)
    
    # 1. Mock a Bullish Engulfing pattern event
    bar = OhlcvBar(
        asset_id=1,
        time=datetime.now(timezone.utc),
        interval="1d",
        open=95.0,
        high=105.0,
        low=90.0,
        close=102.0,
        volume=5000,
        source="test"
    )
    
    # 2. Mock indicators that satisfy all 8 points for a bullish setup
    ind = {
        "ema_20": 110.0,
        "ema_50": 105.0,        # Trend: 20 > 50
        "ema_200": 100.0,       # Structure: 50 > 200, Align: Close(102) > 200
        "bb_lower": 91.0,       # Support: Low(90) <= bb_lower * 1.02
        "rsi_14": 55.0,         # Momentum: > 50
        "atr_14": 4.0,          # RRR: Risk = 102 - 88 = 14, Target = 102 + 21 = 123
        "volume_zscore": 1.5    # Volume: > 1.0
    }
    
    eval_data = engine.evaluate_checklist("bullish_engulfing", bar, ind)
    
    assert eval_data["score"] == 8
    assert eval_data["checklist"]["trend"] is True
    assert eval_data["checklist"]["structure"] is True
    assert eval_data["checklist"]["ema_200_align"] is True
    assert eval_data["checklist"]["support_resistance"] is True
    assert eval_data["checklist"]["momentum"] is True
    assert eval_data["checklist"]["entry_candle"] is True
    assert eval_data["checklist"]["risk_reward"] is True
    assert eval_data["checklist"]["volume"] is True

@pytest.mark.asyncio
async def test_evaluate_checklist_rejected():
    db_session = AsyncMock()
    engine = SetupEngine(db_session)
    
    # 1. Mock a Bearish setup
    bar = OhlcvBar(
        asset_id=1,
        time=datetime.now(timezone.utc),
        interval="1d",
        open=105.0,
        high=110.0,
        low=95.0,
        close=100.0,
        volume=1000,
        source="test"
    )
    
    # 2. Mock indicators that fail almost everything for a bearish setup
    ind = {
        "ema_20": 110.0,
        "ema_50": 105.0,        # Trend: 20 > 50 (fails bearish)
        "ema_200": 100.0,       # Structure: 50 > 200 (fails bearish), Align: Close(100) > 200 (fails)
        "bb_upper": 120.0,      # Resistance: High(110) far from bb_upper (fails)
        "rsi_14": 60.0,         # Momentum: > 50 (fails bearish)
        "atr_14": 20.0,         # RRR: huge ATR ruins Risk Reward (fails)
        "volume_zscore": 0.5    # Volume: < 1.0 (fails)
    }
    
    eval_data = engine.evaluate_checklist("double_top", bar, ind)
    
    # Score is 3: entry_candle (default), rr_valid (default mechanical), and support_resistance (due to ema_50 proximity)
    assert eval_data["score"] == 3
    assert eval_data["checklist"]["trend"] is False
    assert eval_data["checklist"]["structure"] is False
    assert eval_data["checklist"]["ema_200_align"] is False
    assert eval_data["checklist"]["support_resistance"] is True
    assert eval_data["checklist"]["momentum"] is False
    assert eval_data["checklist"]["risk_reward"] is True
    assert eval_data["checklist"]["volume"] is False
