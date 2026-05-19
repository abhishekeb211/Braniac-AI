from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock

import pytest

from market_ai.automation.rule_engine import RuleEngine
from market_ai.db.models import AutomationRule, DataQualityCheck, Signal


@pytest.mark.asyncio
async def test_order_rule_blocks_when_latest_signal_side_mismatches():
    rule = AutomationRule(
        id=10,
        asset_id=1,
        name="test",
        trigger_type="price_cross",
        trigger_config={},
        action_type="order",
        action_config={"side": "BUY", "qty": 1.0},
        is_active=True,
    )
    quality = DataQualityCheck(
        asset_id=1,
        check_date=datetime.now(timezone.utc),
        status="clean",
        issues=[],
    )
    signal = Signal(
        id=20,
        asset_id=1,
        signal="SELL",
        action_class="PASS",
        confidence=0.9,
        entry_price=100.0,
        stop_loss=110.0,
        target_1=80.0,
        created_at=datetime.now(timezone.utc),
    )

    db = MagicMock()
    db.add = MagicMock()
    db.commit = AsyncMock()

    quality_result = MagicMock()
    quality_result.scalar_one_or_none.return_value = quality
    signal_result = MagicMock()
    signal_result.scalar_one_or_none.return_value = signal
    db.execute = AsyncMock(side_effect=[quality_result, signal_result])

    result = await RuleEngine._execute_action(db, rule, current_price=100.0)
    assert result["status"] == "blocked"
    assert "side" in result["reason"].lower()

