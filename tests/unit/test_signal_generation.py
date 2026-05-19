import pytest
from datetime import datetime, timezone
from market_ai.signals.score_engine import ScoreBundle, ComponentScore
from market_ai.signals.rejection_rules import SignalRejectionRules, RejectionResult

@pytest.mark.asyncio
async def test_score_bundle_confidence_and_direction():
    # 1. Test neutral bundle
    bundle = ScoreBundle()
    assert bundle.overall_confidence() == 0.0
    assert bundle.direction() == "NEUTRAL"

    # 2. Test weighted scoring with some available components
    # Weights: trend: 0.15, momentum: 0.10, pattern: 0.20, setup: 0.15, news: 0.20, backtest: 0.10
    # Total active weight: 0.15 (trend) + 0.10 (momentum) = 0.25
    bundle.trend = ComponentScore(value=0.8, available=True, detail={"trend": "bullish"})
    bundle.momentum = ComponentScore(value=0.7, available=True, detail={"rsi": 35})
    
    # Expected overall: (0.15 * 0.8 + 0.10 * 0.7) / 0.25 = (0.12 + 0.07) / 0.25 = 0.19 / 0.25 = 0.76
    assert abs(bundle.overall_confidence() - 0.76) < 0.001

    # 3. Test direction
    assert bundle.direction() == "BUY"

    # 4. Test penalties
    bundle.dq_penalty = 0.5
    # scale factor: (1.0 - 0.5 * 0.5) = 0.75
    # expected: 0.76 * 0.75 = 0.57
    assert abs(bundle.overall_confidence() - 0.57) < 0.001


@pytest.mark.asyncio
async def test_rejection_rules_missing_values():
    rules = SignalRejectionRules(None)
    
    # Missing entry
    res = rules._rule_missing_sl_target(None, 95.0, 110.0)
    assert res.rejected
    assert "Entry price is missing" in res.reason

    # Missing SL
    res = rules._rule_missing_sl_target(100.0, None, 110.0)
    assert res.rejected
    assert "Stop loss is missing" in res.reason

    # Missing target
    res = rules._rule_missing_sl_target(100.0, 95.0, None)
    assert res.rejected
    assert "Target price is missing" in res.reason

    # Valid
    res = rules._rule_missing_sl_target(100.0, 95.0, 110.0)
    assert not res.rejected


@pytest.mark.asyncio
async def test_rejection_rules_rrr_thresholds():
    rules = SignalRejectionRules(None)

    # Entry: 100, SL: 95 (risk = 5), Target 1: 105 (reward = 5) -> RRR = 1.0
    # Default min RRR is 1.5 -> should reject
    res = rules._rule_rrr(100.0, 95.0, 105.0, "BUY", "default")
    assert res.rejected
    assert "is below minimum" in res.reason

    # RRR = 2.0 -> passes default 1.5
    res = rules._rule_rrr(100.0, 95.0, 110.0, "BUY", "default")
    assert not res.rejected

    # Template '5_ema_reversal' has min RRR = 3.0 -> RRR = 2.0 should reject
    res = rules._rule_rrr(100.0, 95.0, 110.0, "BUY", "5_ema_reversal")
    assert res.rejected

    # Custom 50-point stop loss rule check:
    # 1. Stop loss is exactly 50.0, target is 1060.0 (risk=50, reward=60 -> RRR=1.2 < 1.4) -> should reject
    res = rules._rule_rrr(1000.0, 950.0, 1060.0, "BUY", "default")
    assert res.rejected
    assert "Stop loss is set to 50 points" in res.reason

    # 2. Stop loss is exactly 50.0, target is 1075.0 (risk=50, reward=75 -> RRR=1.5 >= 1.4) -> should pass
    res = rules._rule_rrr(1000.0, 950.0, 1075.0, "BUY", "default")
    assert not res.rejected


@pytest.mark.asyncio
async def test_rejection_rules_data_quality():
    rules = SignalRejectionRules(None)

    res = rules._rule_data_quality("clean")
    assert not res.rejected

    res = rules._rule_data_quality("failed")
    assert res.rejected
    assert "signal blocked until data is clean" in res.reason

    res = rules._rule_data_quality("adjustment_pending")
    assert res.rejected
    assert "adjustment_pending" in res.reason
