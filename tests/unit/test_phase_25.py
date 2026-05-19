import pytest
from datetime import datetime, timezone
from unittest.mock import AsyncMock

from market_ai.db.models import OhlcvBar, TradingSetup, PatternEvent
from market_ai.strategies.setup_engine import SetupEngine

@pytest.mark.asyncio
async def test_evaluate_checklist_super_setup_badge():
    """Verify that a setup meeting all 8 criteria receives an 8-point score and is fully validated."""
    db_session = AsyncMock()
    engine = SetupEngine(db_session)
    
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
    
    ind = {
        "ema_20": 110.0,
        "ema_50": 105.0,
        "ema_200": 100.0,
        "bb_lower": 91.0,
        "rsi_14": 55.0,
        "atr_14": 4.0,
        "volume_zscore": 1.5
    }
    
    eval_data = engine.evaluate_checklist("bull_flag", bar, ind)
    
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
async def test_evaluate_checklist_rejected_fewer_than_3():
    """Assert that setups matching fewer than 3 criteria are successfully rejected and blocked."""
    db_session = AsyncMock()
    engine = SetupEngine(db_session)
    
    bar = OhlcvBar(
        asset_id=1,
        time=datetime.now(timezone.utc),
        interval="1d",
        open=105.0,
        high=115.0,
        low=102.0,
        close=103.0,
        volume=1000,
        source="test"
    )
    
    ind = {
        "ema_20": 90.0,
        "ema_50": 95.0,
        "ema_200": 110.0,
        "bb_lower": 80.0,
        "rsi_14": 40.0,
        "atr_14": 50.0,
        "volume_zscore": 0.1
    }
    
    eval_data = engine.evaluate_checklist("bull_flag", bar, ind)
    
    assert eval_data["score"] < 3
    assert eval_data["score"] == 2
