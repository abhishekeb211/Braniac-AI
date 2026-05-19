import pytest
from unittest.mock import AsyncMock, MagicMock
from market_ai.signals.signal_builder import SignalBuilder
from market_ai.signals.score_engine import ScoreBundle, ComponentScore

@pytest.mark.asyncio
async def test_signal_fusion_and_trigger_reason():
    db_session = AsyncMock()
    builder = SignalBuilder(db_session)
    
    # 1. Mock ScoreBundle with strong Technical and strong News
    bundle = ScoreBundle(
        trend=ComponentScore(0.8, available=True, detail={"adx_direction": "bullish", "adx": 30}),
        pattern=ComponentScore(0.9, available=True, detail={"patterns": ["double_bottom"]}),
        news=ComponentScore(0.85, available=True, detail={"event_types": ["earnings"]}),
        backtest=ComponentScore(0.7, available=True, detail={"win_rate": 0.62, "profit_factor": 1.8})
    )
    
    # 2. Verify overall confidence (weighted average)
    # Weights: Trend 0.15, Pattern 0.20, News 0.20, Backtest 0.10
    # Total Weight = 0.15 + 0.20 + 0.20 + 0.10 = 0.65
    # Total Score = (0.15*0.8) + (0.20*0.9) + (0.20*0.85) + (0.10*0.7)
    # Total Score = 0.12 + 0.18 + 0.17 + 0.07 = 0.54
    # Confidence = 0.54 / 0.65 = 0.8307
    
    conf = bundle.overall_confidence()
    assert conf >= 0.83
    
    # 3. Verify Trigger Reason (Phase 38)
    reason = builder._build_trigger_reason(bundle, setup=None, rejected=False)
    
    assert "Confirmed patterns: double_bottom" in reason
    assert "Strong bullish trend" in reason
    assert "News sentiment: 0.85" in reason
    assert "Events: earnings" in reason
    assert "62.0% WR" in reason

@pytest.mark.asyncio
async def test_signal_direction_with_news():
    # Verify that strong negative news can flip direction to SELL
    bundle = ScoreBundle(
        trend=ComponentScore(0.6, available=True), # Slight bullish trend
        news=ComponentScore(0.1, available=True)  # Strong negative news
    )
    
    # Weights: Trend 0.15, News 0.20
    # Total Weight = 0.35
    # Total Score = (0.15*0.6) + (0.20*0.1) = 0.09 + 0.02 = 0.11
    # Directional Score = 0.11 / 0.35 = 0.314 (<= 0.38 is SELL)
    
    assert bundle.direction() == "SELL"
