"""
Unit tests for Automation Rules, Bots, Safety Limits, and Router endpoints.
"""

import pytest
from unittest import mock
from datetime import datetime, timezone, date
from sqlalchemy.ext.asyncio import AsyncSession

from market_ai.db.models import Bot, BotLog, AutomationRule, Signal, Asset, TechnicalIndicator
from market_ai.automation.bot_engine import BotEngine
from market_ai.automation.rule_engine import RuleEngine
from services.api.routers.automation import create_rule, list_rules, create_bot, list_bots, RuleCreate, BotCreate


@pytest.fixture(autouse=True)
def allow_bot_quality_gate(monkeypatch):
    monkeypatch.setattr(
        "market_ai.automation.bot_engine.assert_live_quality_allowed",
        mock.AsyncMock(return_value=None),
    )


@pytest.mark.asyncio
async def test_dca_bot_execution_success():
    """Verify DCA bot executes buy order on interval and updates positions."""
    mock_db = mock.AsyncMock(spec=AsyncSession)

    bot = Bot(
        id=1,
        name="Test DCA",
        bot_type="dca",
        asset_id=10,
        status="running",
        config={"interval": "daily", "qty": 2.0},
        safety_settings={"daily_order_limit": 5, "max_loss_limit": 500.0, "max_position_size": 20.0},
        current_state={}
    )

    # 1. Mock select query to return the bot
    mock_res = mock.MagicMock()
    mock_res.scalar_one_or_none.return_value = bot
    mock_db.execute.return_value = mock_res

    # 2. Run first step (should buy immediately since last_buy_timestamp is not set)
    res = await BotEngine.run_step(mock_db, bot_id=1, current_price=150.0)
    
    assert res["status"] == "running"
    assert res["execution_result"]["action"] == "buy"
    assert res["execution_result"]["qty"] == 2.0
    assert res["state"]["positions_qty"] == 2.0
    assert res["state"]["average_entry"] == 150.0
    assert res["state"]["orders_count_today"] == 1

    # 3. Run second step immediately (interval has not elapsed, should hold)
    res_hold = await BotEngine.run_step(mock_db, bot_id=1, current_price=150.0)
    assert res_hold["execution_result"]["action"] == "hold"


@pytest.mark.asyncio
async def test_grid_bot_execution_success():
    """Verify Grid bot initializes levels and triggers buy/sell orders correctly."""
    mock_db = mock.AsyncMock(spec=AsyncSession)

    bot = Bot(
        id=2,
        name="Test Grid",
        bot_type="grid",
        asset_id=10,
        status="running",
        config={"upper_price": 120.0, "lower_price": 80.0, "grid_levels": 3, "qty_per_level": 1.0},
        safety_settings={"daily_order_limit": 5, "max_loss_limit": 500.0, "max_position_size": 20.0},
        current_state={}
    )

    mock_res = mock.MagicMock()
    mock_res.scalar_one_or_none.return_value = bot
    mock_db.execute.return_value = mock_res

    # Step 1: Run with current_price = 100 (reference price / mid level). Initializes levels.
    res_init = await BotEngine.run_step(mock_db, bot_id=2, current_price=100.0)
    assert "levels" in res_init["state"]
    # Levels should be [80.0, 100.0, 120.0]
    prices = [lvl["price"] for lvl in res_init["state"]["levels"]]
    assert prices == [80.0, 100.0, 120.0]

    # Step 2: Price drops to 79.0 (crosses 80.0 buy level) -> Trigger Grid Buy
    res_buy = await BotEngine.run_step(mock_db, bot_id=2, current_price=79.0)
    assert res_buy["execution_result"]["action"] == "buy"
    assert res_buy["state"]["positions_qty"] == 1.0
    assert res_buy["state"]["average_entry"] == 79.0
    # Level 80 should be buy_placed
    lvl_80 = [l for l in res_buy["state"]["levels"] if l["price"] == 80.0][0]
    assert lvl_80["status"] == "buy_placed"

    # Step 3: Price rises back to 81.0 (crosses 80.0 sell level) -> Trigger Grid Sell (take profit)
    res_sell = await BotEngine.run_step(mock_db, bot_id=2, current_price=81.0)
    assert res_sell["execution_result"]["action"] == "sell"
    assert res_sell["state"]["positions_qty"] == 0.0
    assert pytest.approx(res_sell["state"]["pnl"]) == 2.0 # (81.0 - 79.0) * 1.0


@pytest.mark.asyncio
async def test_signal_bot_execution_success():
    """Verify Signal bot buys on BUY signal and exits/sells on SELL signal."""
    mock_db = mock.AsyncMock(spec=AsyncSession)

    bot = Bot(
        id=3,
        name="Test Signal",
        bot_type="signal",
        asset_id=10,
        status="running",
        config={"qty": 5.0},
        safety_settings={"daily_order_limit": 5, "max_loss_limit": 500.0, "max_position_size": 20.0},
        current_state={}
    )

    # Mock Signal query
    mock_signal = Signal(
        id=101,
        asset_id=10,
        signal="BUY",
        action_class="PASS",
        entry_price=200.0,
        stop_loss=190.0,
        target_1=220.0,
        created_at=datetime.now(timezone.utc),
    )

    mock_res_bot = mock.MagicMock()
    mock_res_bot.scalar_one_or_none.return_value = bot

    mock_res_sig = mock.MagicMock()
    mock_res_sig.scalar_one_or_none.return_value = mock_signal

    mock_db.execute.side_effect = [mock_res_bot, mock_res_sig]

    # Step 1: Run step, should trigger buy
    res_buy = await BotEngine.run_step(mock_db, bot_id=3, current_price=200.0)
    assert res_buy["execution_result"]["action"] == "buy"
    assert res_buy["state"]["positions_qty"] == 5.0
    assert res_buy["state"]["average_entry"] == 200.0

    # Step 2: Next iteration, Signal becomes SELL
    mock_signal_sell = Signal(
        id=102,
        asset_id=10,
        signal="SELL",
        action_class="PASS",
        created_at=datetime.now(timezone.utc),
    )
    mock_res_sig_sell = mock.MagicMock()
    mock_res_sig_sell.scalar_one_or_none.return_value = mock_signal_sell

    mock_db.execute.side_effect = [mock_res_bot, mock_res_sig_sell]

    # Run step, should trigger sell
    res_sell = await BotEngine.run_step(mock_db, bot_id=3, current_price=210.0)
    assert res_sell["execution_result"]["action"] == "sell"
    assert res_sell["state"]["positions_qty"] == 0.0
    assert res_sell["state"]["pnl"] == 50.0 # (210 - 200) * 5


@pytest.mark.asyncio
async def test_bot_safety_gate_daily_order_limit():
    """Verify daily order limit safety gate pauses/blocks further bot orders."""
    mock_db = mock.AsyncMock(spec=AsyncSession)

    bot = Bot(
        id=4,
        name="Limited DCA",
        bot_type="dca",
        asset_id=10,
        status="running",
        config={"interval": "daily", "qty": 1.0},
        safety_settings={"daily_order_limit": 1, "max_loss_limit": 500.0, "max_position_size": 20.0},
        current_state={
            "positions_qty": 0.0,
            "average_entry": 0.0,
            "total_loss_today": 0.0,
            "orders_count_today": 1, # Already 1 order today! Limit is 1!
            "last_order_date": date.today().isoformat(),
            "pnl": 0.0,
        }
    )

    mock_res = mock.MagicMock()
    mock_res.scalar_one_or_none.return_value = bot
    mock_db.execute.return_value = mock_res

    res = await BotEngine.run_step(mock_db, bot_id=4, current_price=100.0)
    # Action should be skipped/blocked due to limit
    assert res["execution_result"]["action"] == "skip"
    assert "Daily order limit reached" in res["execution_result"]["reason"]


@pytest.mark.asyncio
async def test_bot_safety_gate_max_loss_limit():
    """Verify bot with daily loss exceeding threshold gets paused/errored."""
    mock_db = mock.AsyncMock(spec=AsyncSession)

    bot = Bot(
        id=5,
        name="Safe DCA",
        bot_type="dca",
        asset_id=10,
        status="running",
        config={"interval": "daily", "qty": 1.0},
        safety_settings={"daily_order_limit": 5, "max_loss_limit": 100.0, "max_position_size": 20.0},
        current_state={
            "positions_qty": 5.0,
            "average_entry": 100.0,
            "total_loss_today": 120.0, # Exceeds limit 100!
            "orders_count_today": 1,
            "last_order_date": date.today().isoformat(),
        }
    )

    mock_res = mock.MagicMock()
    mock_res.scalar_one_or_none.return_value = bot
    mock_db.execute.return_value = mock_res

    res = await BotEngine.run_step(mock_db, bot_id=5, current_price=100.0)
    assert res["status"] == "error"
    assert res["reason"] == "Daily loss limit exceeded."


@pytest.mark.asyncio
async def test_bot_safety_gate_max_position_size():
    """Verify bot execution blocks orders that would exceed max position size constraint."""
    mock_db = mock.AsyncMock(spec=AsyncSession)

    bot = Bot(
        id=6,
        name="Size Restricted Grid",
        bot_type="grid",
        asset_id=10,
        status="running",
        config={"upper_price": 120.0, "lower_price": 80.0, "grid_levels": 3, "qty_per_level": 5.0},
        safety_settings={"daily_order_limit": 5, "max_loss_limit": 500.0, "max_position_size": 8.0}, # Max pos: 8
        current_state={
            "positions_qty": 5.0, # Active position: 5
            "average_entry": 100.0,
            "total_loss_today": 0.0,
            "orders_count_today": 1,
            "last_order_date": date.today().isoformat(),
            "levels": [{"price": 80.0, "status": "idle"}, {"price": 100.0, "status": "idle"}, {"price": 120.0, "status": "idle"}],
            "last_grid_price": 100.0
        }
    )

    mock_res = mock.MagicMock()
    mock_res.scalar_one_or_none.return_value = bot
    mock_db.execute.return_value = mock_res

    # Price drops to 79 (grid buy level 80 triggers).
    # Since qty_per_level is 5, adding it to 5 would make position 10.
    # 10 > 8 (max position size), so it should skip the buy.
    res = await BotEngine.run_step(mock_db, bot_id=6, current_price=79.0)
    assert res["execution_result"]["action"] == "hold"


@pytest.mark.asyncio
async def test_global_kill_switch():
    """Verify global kill switch pauses all running bots and liquidates active positions."""
    mock_db = mock.AsyncMock(spec=AsyncSession)

    bot_1 = Bot(id=10, name="Bot 1", bot_type="dca", status="running", current_state={"positions_qty": 4.0})
    bot_2 = Bot(id=11, name="Bot 2", bot_type="grid", status="running", current_state={"positions_qty": 0.0})

    mock_res = mock.MagicMock()
    mock_res.scalars.return_value.all.return_value = [bot_1, bot_2]
    mock_db.execute.return_value = mock_res

    res = await BotEngine.global_kill_switch(mock_db)
    
    assert res["status"] == "success"
    assert res["stopped_bots_count"] == 2
    assert bot_1.status == "paused"
    assert bot_2.status == "paused"
    assert bot_1.current_state["positions_qty"] == 0.0 # Liquidated!


# ── RuleEngine Tests ──────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_rule_engine_price_cross_trigger():
    """Verify price crossing triggers no-code rule evaluation correctly."""
    mock_db = mock.AsyncMock(spec=AsyncSession)

    rule = AutomationRule(
        id=21,
        name="AAPL Cross 150",
        asset_id=1,
        trigger_type="price_cross",
        trigger_config={"value": 150.0, "direction": "above", "last_price": 149.0},
        action_type="alert",
        action_config={"message": "AAPL crossed 150!"},
        is_active=True
    )

    # Test 1: Price went above 150 (from 149 to 151) -> Should trigger
    triggered = await RuleEngine._check_trigger(mock_db, rule, current_price=151.0, current_pnl=0.0)
    assert triggered is True

    # Check that rule.trigger_config was updated with the new last_price
    assert rule.trigger_config["last_price"] == 151.0

    # Test 2: Price stays above 150 (from 151 to 152) -> Should NOT trigger again (no cross)
    triggered_no = await RuleEngine._check_trigger(mock_db, rule, current_price=152.0, current_pnl=0.0)
    assert triggered_no is False


@pytest.mark.asyncio
async def test_rule_engine_indicator_condition_trigger():
    """Verify technical indicator threshold triggers evaluate correctly."""
    mock_db = mock.AsyncMock(spec=AsyncSession)

    rule = AutomationRule(
        id=22,
        name="RSI Overbought",
        asset_id=1,
        trigger_type="indicator_condition",
        trigger_config={"indicator": "rsi_14", "operator": "gt", "value": 70.0},
        action_type="order",
        action_config={"side": "SELL", "qty": 10.0},
        is_active=True
    )

    # Mock indicator query returning RSI = 75.0 (overbought)
    mock_indicator = TechnicalIndicator(
        id=1, asset_id=1, name="rsi_14", value=75.0, indicator_date=datetime.now(timezone.utc)
    )
    mock_res = mock.MagicMock()
    mock_res.scalar_one_or_none.return_value = mock_indicator
    mock_db.execute.return_value = mock_res

    triggered = await RuleEngine._check_trigger(mock_db, rule, current_price=150.0, current_pnl=0.0)
    assert triggered is True


# ── FastAPI Router Tests ──────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_api_router_create_rule():
    """Verify endpoint successfully validates schema and creates a rule."""
    mock_db = mock.AsyncMock(spec=AsyncSession)
    
    # Mock Asset existence check
    mock_asset = Asset(id=1, internal_symbol="AAPL")
    mock_res_asset = mock.MagicMock()
    mock_res_asset.scalar_one_or_none.return_value = mock_asset
    mock_db.execute.return_value = mock_res_asset

    payload = RuleCreate(
        name="My Test Rule",
        asset_id=1,
        trigger_type="price_cross",
        trigger_config={"value": 150.0},
        action_type="alert",
        action_config={"message": "Crossed!"}
    )

    res = await create_rule(payload=payload, db=mock_db)
    assert res.name == "My Test Rule"
    assert res.asset_id == 1
    assert res.trigger_type == "price_cross"
    assert res.is_active is True


# ── alert_to_order bot type ───────────────────────────────────────────────────

def _make_alert_bot(bot_id: int = 20, config: dict | None = None) -> Bot:
    return Bot(
        id=bot_id,
        name="Alert Bot",
        bot_type="alert_to_order",
        asset_id=10,
        status="running",
        config=config or {
            "alert_threshold_price": 100.0,
            "alert_direction": "above",
            "order_side": "BUY",
            "qty": 2.0,
        },
        safety_settings={"daily_order_limit": 5, "max_loss_limit": 500.0, "max_position_size": 20.0},
        current_state={},
    )


@pytest.mark.asyncio
async def test_alert_to_order_triggers_buy_above_threshold():
    """Price crosses above threshold → buy action."""
    mock_db = mock.AsyncMock(spec=AsyncSession)
    bot = _make_alert_bot()
    mock_res = mock.MagicMock()
    mock_res.scalar_one_or_none.return_value = bot
    mock_db.execute.return_value = mock_res

    # First step: last_checked_price defaults to current (90), no cross yet
    res_hold = await BotEngine.run_step(mock_db, bot_id=20, current_price=90.0)
    assert res_hold["execution_result"]["action"] == "hold"

    # Second step: price crosses 100 from below
    res_buy = await BotEngine.run_step(mock_db, bot_id=20, current_price=101.0)
    assert res_buy["execution_result"]["action"] == "buy"
    assert res_buy["execution_result"]["qty"] == 2.0


@pytest.mark.asyncio
async def test_alert_to_order_triggers_sell_below_threshold():
    """Price crosses below threshold with SELL order_side → sell action."""
    mock_db = mock.AsyncMock(spec=AsyncSession)
    bot = _make_alert_bot(bot_id=21, config={
        "alert_threshold_price": 100.0,
        "alert_direction": "below",
        "order_side": "SELL",
        "qty": 1.0,
    })
    # Pre-seed state: has position and last_checked_price above threshold
    bot.current_state = {
        "positions_qty": 5.0,
        "average_entry": 110.0,
        "last_checked_price": 102.0,
        "orders_count_today": 0,
        "total_loss_today": 0.0,
        "last_order_date": date.today().isoformat(),
        "pnl": 0.0,
    }
    mock_res = mock.MagicMock()
    mock_res.scalar_one_or_none.return_value = bot
    mock_db.execute.return_value = mock_res

    res = await BotEngine.run_step(mock_db, bot_id=21, current_price=99.0)
    assert res["execution_result"]["action"] == "sell"
    assert res["execution_result"]["qty"] == 1.0


@pytest.mark.asyncio
async def test_alert_to_order_hold_when_threshold_not_crossed():
    """Price stays below threshold → hold."""
    mock_db = mock.AsyncMock(spec=AsyncSession)
    bot = _make_alert_bot(bot_id=22)
    bot.current_state = {
        "positions_qty": 0.0,
        "average_entry": 0.0,
        "last_checked_price": 90.0,
        "orders_count_today": 0,
        "total_loss_today": 0.0,
        "last_order_date": date.today().isoformat(),
        "pnl": 0.0,
    }
    mock_res = mock.MagicMock()
    mock_res.scalar_one_or_none.return_value = bot
    mock_db.execute.return_value = mock_res

    # Still below threshold 100
    res = await BotEngine.run_step(mock_db, bot_id=22, current_price=95.0)
    assert res["execution_result"]["action"] == "hold"


@pytest.mark.asyncio
async def test_alert_to_order_no_retrigger_within_1pct():
    """Price stays within 1% of last trigger price → no re-trigger."""
    mock_db = mock.AsyncMock(spec=AsyncSession)
    bot = _make_alert_bot(bot_id=23)
    bot.current_state = {
        "positions_qty": 2.0,
        "average_entry": 101.0,
        "last_checked_price": 98.0,  # was below threshold
        "last_trigger_price": 101.0,  # just triggered at 101
        "orders_count_today": 1,
        "total_loss_today": 0.0,
        "last_order_date": date.today().isoformat(),
        "pnl": 0.0,
    }
    mock_res = mock.MagicMock()
    mock_res.scalar_one_or_none.return_value = bot
    mock_db.execute.return_value = mock_res

    # 101.5 is only 0.5% away from last_trigger_price 101.0 → no retrigger
    res = await BotEngine.run_step(mock_db, bot_id=23, current_price=101.5)
    assert res["execution_result"]["action"] == "hold"


@pytest.mark.asyncio
async def test_alert_to_order_daily_limit_blocks():
    """Daily order limit reached → skip."""
    mock_db = mock.AsyncMock(spec=AsyncSession)
    bot = _make_alert_bot(bot_id=24)
    bot.current_state = {
        "positions_qty": 0.0,
        "average_entry": 0.0,
        "last_checked_price": 95.0,
        "orders_count_today": 5,  # at limit
        "total_loss_today": 0.0,
        "last_order_date": date.today().isoformat(),
        "pnl": 0.0,
    }
    mock_res = mock.MagicMock()
    mock_res.scalar_one_or_none.return_value = bot
    mock_db.execute.return_value = mock_res

    res = await BotEngine.run_step(mock_db, bot_id=24, current_price=101.0)
    assert res["execution_result"]["action"] == "skip"
    assert "limit" in res["execution_result"]["reason"].lower()


@pytest.mark.asyncio
async def test_alert_to_order_rule_id_not_found():
    """rule_id mode: DB returns no rule → hold with reason."""
    mock_db = mock.AsyncMock(spec=AsyncSession)
    bot = _make_alert_bot(bot_id=25, config={"rule_id": 999, "order_side": "BUY", "qty": 1.0})
    bot.current_state = {
        "positions_qty": 0.0,
        "average_entry": 0.0,
        "orders_count_today": 0,
        "total_loss_today": 0.0,
        "last_order_date": date.today().isoformat(),
        "pnl": 0.0,
    }

    # First call: bot lookup returns bot; second call: rule lookup returns None
    mock_res_bot = mock.MagicMock()
    mock_res_bot.scalar_one_or_none.return_value = bot
    mock_res_none = mock.MagicMock()
    mock_res_none.scalar_one_or_none.return_value = None
    mock_db.execute.side_effect = [mock_res_bot, mock_res_none]

    res = await BotEngine.run_step(mock_db, bot_id=25, current_price=101.0)
    assert res["execution_result"]["action"] == "hold"
    assert "not found" in res["execution_result"]["reason"].lower()


# ── rebalancing bot type ───────────────────────────────────────────────────────

def _make_rebalancing_bot(bot_id: int = 30, state: dict | None = None, config: dict | None = None) -> Bot:
    return Bot(
        id=bot_id,
        name="Rebalance Bot",
        bot_type="rebalancing",
        asset_id=10,
        status="running",
        config=config or {
            "target_allocation_pct": 20.0,   # want 20% of portfolio
            "portfolio_value_est": 10000.0,
            "rebalance_threshold_pct": 5.0,
        },
        safety_settings={"daily_order_limit": 5, "max_loss_limit": 500.0, "max_position_size": 50.0},
        current_state=state or {
            "positions_qty": 0.0,
            "average_entry": 0.0,
            "orders_count_today": 0,
            "total_loss_today": 0.0,
            "last_order_date": date.today().isoformat(),
            "pnl": 0.0,
        },
    )


@pytest.mark.asyncio
async def test_rebalancing_buys_when_underweight():
    """Current allocation < target - threshold → buy delta."""
    mock_db = mock.AsyncMock(spec=AsyncSession)
    # 0 qty × $100 = 0% allocation; target 20%; threshold 5% → deviation = -20% → buy
    bot = _make_rebalancing_bot(bot_id=30)
    mock_res = mock.MagicMock()
    mock_res.scalar_one_or_none.return_value = bot
    mock_db.execute.return_value = mock_res

    res = await BotEngine.run_step(mock_db, bot_id=30, current_price=100.0)
    assert res["execution_result"]["action"] == "buy"
    # target = 20% of 10000 = 2000; qty = 2000 / 100 = 20
    assert pytest.approx(res["execution_result"]["qty"], abs=0.01) == 20.0


@pytest.mark.asyncio
async def test_rebalancing_sells_when_overweight():
    """Current allocation > target + threshold → sell delta."""
    mock_db = mock.AsyncMock(spec=AsyncSession)
    # 50 qty × $100 = $5000 = 50% of $10000; target 20%; threshold 5% → overweight → sell
    state = {
        "positions_qty": 50.0,
        "average_entry": 90.0,
        "orders_count_today": 0,
        "total_loss_today": 0.0,
        "last_order_date": date.today().isoformat(),
        "pnl": 0.0,
    }
    bot = _make_rebalancing_bot(bot_id=31, state=state)
    mock_res = mock.MagicMock()
    mock_res.scalar_one_or_none.return_value = bot
    mock_db.execute.return_value = mock_res

    res = await BotEngine.run_step(mock_db, bot_id=31, current_price=100.0)
    assert res["execution_result"]["action"] == "sell"
    # target qty = 2000/100 = 20; current = 50; sell delta = 30
    assert pytest.approx(res["execution_result"]["qty"], abs=0.01) == 30.0


@pytest.mark.asyncio
async def test_rebalancing_holds_within_threshold():
    """Allocation within threshold → hold."""
    mock_db = mock.AsyncMock(spec=AsyncSession)
    # 19 qty × $100 = $1900 = 19% of $10000; target 20%; threshold 5% → within range
    state = {
        "positions_qty": 19.0,
        "average_entry": 100.0,
        "orders_count_today": 0,
        "total_loss_today": 0.0,
        "last_order_date": date.today().isoformat(),
        "pnl": 0.0,
    }
    bot = _make_rebalancing_bot(bot_id=32, state=state)
    mock_res = mock.MagicMock()
    mock_res.scalar_one_or_none.return_value = bot
    mock_db.execute.return_value = mock_res

    res = await BotEngine.run_step(mock_db, bot_id=32, current_price=100.0)
    assert res["execution_result"]["action"] == "hold"


@pytest.mark.asyncio
async def test_rebalancing_holds_when_portfolio_value_zero():
    """portfolio_value_est=0 → hold with explanation."""
    mock_db = mock.AsyncMock(spec=AsyncSession)
    bot = _make_rebalancing_bot(bot_id=33, config={
        "target_allocation_pct": 20.0,
        "portfolio_value_est": 0.0,
        "rebalance_threshold_pct": 5.0,
    })
    mock_res = mock.MagicMock()
    mock_res.scalar_one_or_none.return_value = bot
    mock_db.execute.return_value = mock_res

    res = await BotEngine.run_step(mock_db, bot_id=33, current_price=100.0)
    assert res["execution_result"]["action"] == "hold"
    assert "portfolio_value_est" in res["execution_result"]["reason"]


@pytest.mark.asyncio
async def test_rebalancing_daily_limit_blocks():
    """Daily order limit reached → skip."""
    mock_db = mock.AsyncMock(spec=AsyncSession)
    state = {
        "positions_qty": 0.0,
        "average_entry": 0.0,
        "orders_count_today": 5,
        "total_loss_today": 0.0,
        "last_order_date": date.today().isoformat(),
        "pnl": 0.0,
    }
    bot = _make_rebalancing_bot(bot_id=34, state=state)
    mock_res = mock.MagicMock()
    mock_res.scalar_one_or_none.return_value = bot
    mock_db.execute.return_value = mock_res

    res = await BotEngine.run_step(mock_db, bot_id=34, current_price=100.0)
    assert res["execution_result"]["action"] == "skip"


# ── Unknown bot type ───────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_unknown_bot_type_returns_error_dict():
    """Any unsupported bot_type in run_step should return an error action dict."""
    mock_db = mock.AsyncMock(spec=AsyncSession)
    bot = Bot(
        id=40,
        name="Unknown Bot",
        bot_type="magic_bot",  # not a supported type
        asset_id=10,
        status="running",
        config={},
        safety_settings={"daily_order_limit": 5, "max_loss_limit": 500.0, "max_position_size": 20.0},
        current_state={},
    )
    mock_res = mock.MagicMock()
    mock_res.scalar_one_or_none.return_value = bot
    mock_db.execute.return_value = mock_res

    res = await BotEngine.run_step(mock_db, bot_id=40, current_price=100.0)
    assert res["execution_result"]["action"] == "error"
    assert "magic_bot" in res["execution_result"]["reason"]


# ── Trailing Stop bot ──────────────────────────────────────────────────────────

def _make_trailing_stop_bot(bot_id: int = 50, trailing_pct: float = 5.0, state: dict | None = None) -> Bot:
    return Bot(
        id=bot_id,
        name=f"TrailingStop-{bot_id}",
        bot_type="trailing_stop",
        asset_id=10,
        status="running",
        config={"trailing_pct": trailing_pct, "entry_qty": 1.0},
        safety_settings={"daily_order_limit": 5, "max_loss_limit": 500.0, "max_position_size": 20.0},
        current_state=state if state is not None else {
            "positions_qty": 0.0,
            "average_entry": 0.0,
            "peak_price": 0.0,
            "orders_count_today": 0,
            "total_loss_today": 0.0,
            "last_order_date": date.today().isoformat(),
            "pnl": 0.0,
        },
    )


@pytest.mark.asyncio
async def test_trailing_stop_enters_long_when_no_position():
    """With no open position, trailing stop should enter a buy."""
    mock_db = mock.AsyncMock(spec=AsyncSession)
    bot = _make_trailing_stop_bot(bot_id=50)
    mock_res = mock.MagicMock()
    mock_res.scalar_one_or_none.return_value = bot
    mock_db.execute.return_value = mock_res

    res = await BotEngine.run_step(mock_db, bot_id=50, current_price=100.0)
    assert res["execution_result"]["action"] == "buy"
    assert res["execution_result"]["qty"] == 1.0


@pytest.mark.asyncio
async def test_trailing_stop_holds_above_stop():
    """Price above trailing stop → hold, peak updated."""
    mock_db = mock.AsyncMock(spec=AsyncSession)
    state = {
        "positions_qty": 1.0,
        "average_entry": 95.0,
        "peak_price": 105.0,  # peak was 105
        "orders_count_today": 1,
        "total_loss_today": 0.0,
        "last_order_date": date.today().isoformat(),
        "pnl": 0.0,
    }
    bot = _make_trailing_stop_bot(bot_id=51, trailing_pct=5.0, state=state)
    mock_res = mock.MagicMock()
    mock_res.scalar_one_or_none.return_value = bot
    mock_db.execute.return_value = mock_res

    # 103.0 > stop (105 * 0.95 = 99.75) → hold
    res = await BotEngine.run_step(mock_db, bot_id=51, current_price=103.0)
    assert res["execution_result"]["action"] == "hold"


@pytest.mark.asyncio
async def test_trailing_stop_triggers_sell_when_price_drops():
    """Price drops below trailing stop → sell."""
    mock_db = mock.AsyncMock(spec=AsyncSession)
    state = {
        "positions_qty": 1.0,
        "average_entry": 95.0,
        "peak_price": 110.0,   # peak = 110, stop = 110 * 0.95 = 104.5
        "orders_count_today": 1,
        "total_loss_today": 0.0,
        "last_order_date": date.today().isoformat(),
        "pnl": 0.0,
    }
    bot = _make_trailing_stop_bot(bot_id=52, trailing_pct=5.0, state=state)
    mock_res = mock.MagicMock()
    mock_res.scalar_one_or_none.return_value = bot
    mock_db.execute.return_value = mock_res

    # 103.0 < 104.5 → sell triggered
    res = await BotEngine.run_step(mock_db, bot_id=52, current_price=103.0)
    assert res["execution_result"]["action"] == "sell"
    assert res["execution_result"]["qty"] == 1.0


@pytest.mark.asyncio
async def test_trailing_stop_peak_updates_on_new_high():
    """New high during open position → peak_price updated, still holds."""
    mock_db = mock.AsyncMock(spec=AsyncSession)
    state = {
        "positions_qty": 1.0,
        "average_entry": 95.0,
        "peak_price": 105.0,
        "orders_count_today": 1,
        "total_loss_today": 0.0,
        "last_order_date": date.today().isoformat(),
        "pnl": 0.0,
    }
    bot = _make_trailing_stop_bot(bot_id=53, trailing_pct=5.0, state=state)
    mock_res = mock.MagicMock()
    mock_res.scalar_one_or_none.return_value = bot
    mock_db.execute.return_value = mock_res

    # New high 115 > old peak 105 → peak updated; stop = 115 * 0.95 = 109.25
    # price 115 > 109.25 → hold
    res = await BotEngine.run_step(mock_db, bot_id=53, current_price=115.0)
    assert res["execution_result"]["action"] == "hold"
    assert res["state"]["peak_price"] == pytest.approx(115.0)


# ── create_bot API validation ──────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_create_bot_422_for_unknown_type():
    """POST /bots with unsupported bot_type raises HTTPException 422."""
    from fastapi import HTTPException
    mock_db = mock.AsyncMock(spec=AsyncSession)

    payload = BotCreate(
        name="Bad Bot",
        bot_type="magic_bot",
        asset_id=1,
        config={},
        safety_settings={},
    )
    with pytest.raises(HTTPException) as exc_info:
        await create_bot(payload=payload, db=mock_db)
    assert exc_info.value.status_code == 422


@pytest.mark.asyncio
async def test_create_bot_accepts_dca():
    """POST /bots with bot_type='dca' passes validation (asset check only)."""
    from fastapi import HTTPException
    mock_db = mock.AsyncMock(spec=AsyncSession)

    # Asset not found → should raise 404, not 422 (meaning bot_type passed)
    mock_res = mock.MagicMock()
    mock_res.scalar_one_or_none.return_value = None
    mock_db.execute.return_value = mock_res

    payload = BotCreate(
        name="Good DCA",
        bot_type="dca",
        asset_id=999,
        config={},
        safety_settings={},
    )
    with pytest.raises(HTTPException) as exc_info:
        await create_bot(payload=payload, db=mock_db)
    assert exc_info.value.status_code == 404  # asset not found, not 422


@pytest.mark.asyncio
async def test_create_bot_accepts_alert_to_order():
    """alert_to_order is in SUPPORTED_BOT_TYPES → passes type check."""
    from fastapi import HTTPException
    mock_db = mock.AsyncMock(spec=AsyncSession)

    mock_res = mock.MagicMock()
    mock_res.scalar_one_or_none.return_value = None
    mock_db.execute.return_value = mock_res

    payload = BotCreate(
        name="Alert Bot",
        bot_type="alert_to_order",
        asset_id=999,
        config={},
        safety_settings={},
    )
    with pytest.raises(HTTPException) as exc_info:
        await create_bot(payload=payload, db=mock_db)
    assert exc_info.value.status_code == 404  # passes type check, fails on asset


@pytest.mark.asyncio
async def test_create_bot_accepts_rebalancing():
    """rebalancing is in SUPPORTED_BOT_TYPES → passes type check."""
    from fastapi import HTTPException
    mock_db = mock.AsyncMock(spec=AsyncSession)

    mock_res = mock.MagicMock()
    mock_res.scalar_one_or_none.return_value = None
    mock_db.execute.return_value = mock_res

    payload = BotCreate(
        name="Rebalance Bot",
        bot_type="rebalancing",
        asset_id=999,
        config={},
        safety_settings={},
    )
    with pytest.raises(HTTPException) as exc_info:
        await create_bot(payload=payload, db=mock_db)
    assert exc_info.value.status_code == 404


@pytest.mark.asyncio
async def test_create_bot_accepts_trailing_stop():
    """trailing_stop is in SUPPORTED_BOT_TYPES → passes type check."""
    from fastapi import HTTPException
    mock_db = mock.AsyncMock(spec=AsyncSession)

    mock_res = mock.MagicMock()
    mock_res.scalar_one_or_none.return_value = None
    mock_db.execute.return_value = mock_res

    payload = BotCreate(
        name="Trailing Stop Bot",
        bot_type="trailing_stop",
        asset_id=999,
        config={"trailing_pct": 5.0},
        safety_settings={},
    )
    with pytest.raises(HTTPException) as exc_info:
        await create_bot(payload=payload, db=mock_db)
    assert exc_info.value.status_code == 404  # passes type check, fails on asset
