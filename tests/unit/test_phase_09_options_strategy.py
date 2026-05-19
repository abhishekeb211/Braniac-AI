from datetime import date
from decimal import Decimal
from unittest import mock

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from market_ai.db.models import AdvancedOrderLeg, AdvancedOrderWorkflow, Asset, OptionStrategy, OptionStrategyLeg, User
from market_ai.derivatives.strategy_builder import StrategyLeg, aggregate_greeks, strategy_payoff, template_legs
from services.api.routers import options
from services.api.routers.options import StrategyCreateRequest, StrategyLegRequest, StrategyScenarioRequest, create_strategy, convert_strategy_to_basket


def test_strategy_payoff_and_greeks_for_bull_call_spread():
    expiry = date(2026, 5, 28)
    legs = [
        StrategyLeg("call", "BUY", Decimal("100"), expiry, 1, Decimal("8"), delta=0.6, gamma=0.04),
        StrategyLeg("call", "SELL", Decimal("110"), expiry, 1, Decimal("3"), delta=0.35, gamma=0.02),
    ]

    analysis = strategy_payoff(legs, [Decimal("95"), Decimal("100"), Decimal("105"), Decimal("110"), Decimal("115")])

    assert analysis["max_loss"] == -5.0
    assert analysis["max_profit"] == 5.0
    assert 105.0 in analysis["breakevens"]
    assert aggregate_greeks(legs)["delta"] == 0.25
    assert aggregate_greeks(legs)["gamma"] == 0.02


def test_strategy_template_creates_iron_condor_legs():
    legs = template_legs("iron_condor", Decimal("100"), date(2026, 5, 28), 2)

    assert len(legs) == 4
    assert [leg.side for leg in legs] == ["BUY", "SELL", "SELL", "BUY"]
    assert {leg.option_type for leg in legs} == {"call", "put"}


@pytest.mark.asyncio
async def test_create_strategy_persists_legs_and_returns_analysis():
    db = mock.AsyncMock(spec=AsyncSession)
    user = User(id=7, username="options_user", role="user", is_active=True)
    underlying = Asset(id=1, internal_symbol="INDEX_NIFTY50", display_symbol="NIFTY", asset_type="index")

    asset_res = mock.MagicMock()
    asset_res.scalar_one_or_none.return_value = underlying
    legs_res = mock.MagicMock()
    legs_res.scalars.return_value.all.return_value = [
        OptionStrategyLeg(
            id=1,
            strategy_id=44,
            option_type="call",
            side="BUY",
            strike_price=Decimal("22000"),
            expiry=date(2026, 5, 28),
            quantity=1,
            premium=Decimal("100"),
            leg_index=0,
        )
    ]
    db.execute.side_effect = [asset_res, legs_res]

    def assign_id(obj):
        if isinstance(obj, OptionStrategy):
            obj.id = 44

    db.add.side_effect = assign_id

    with mock.patch.object(options, "resolve_to_record", return_value={"internal_symbol": "INDEX_NIFTY50"}):
        response = await create_strategy(
            StrategyCreateRequest(
                name="Long Call",
                underlying_symbol="NIFTY",
                underlying_price=22100,
                template_name="long_call",
                legs=[
                    StrategyLegRequest(
                        option_type="call",
                        side="BUY",
                        strike_price=22000,
                        expiry=date(2026, 5, 28),
                        quantity=1,
                        premium=100,
                    )
                ],
            ),
            current_user=user,
            db=db,
        )

    assert response.id == 44
    assert response.analysis["greeks"]["delta"] == 0.0
    assert any(isinstance(call.args[0], OptionStrategyLeg) for call in db.add.call_args_list)
    db.commit.assert_awaited()


@pytest.mark.asyncio
async def test_convert_strategy_to_basket_creates_workflow_legs():
    db = mock.AsyncMock(spec=AsyncSession)
    user = User(id=8, username="basket_user", role="user", is_active=True)
    strategy = OptionStrategy(id=55, user_id=8, name="Spread", underlying_symbol="INDEX_NIFTY50", status="saved")
    leg = OptionStrategyLeg(
        id=1,
        strategy_id=55,
        option_type="put",
        side="SELL",
        strike_price=Decimal("22000"),
        expiry=date(2026, 5, 28),
        quantity=1,
        premium=Decimal("80"),
        leg_index=0,
    )

    strategy_res = mock.MagicMock()
    strategy_res.scalar_one_or_none.return_value = strategy
    legs_res = mock.MagicMock()
    legs_res.scalars.return_value.all.return_value = [leg]
    db.execute.side_effect = [strategy_res, legs_res]

    def assign_id(obj):
        if isinstance(obj, AdvancedOrderWorkflow):
            obj.id = 77

    db.add.side_effect = assign_id

    result = await convert_strategy_to_basket(strategy_id=55, current_user=user, db=db)

    assert result["workflow_key"] == "strategy-basket-55"
    assert result["legs"] == 1
    assert any(isinstance(call.args[0], AdvancedOrderLeg) for call in db.add.call_args_list)


@pytest.mark.asyncio
async def test_scenario_request_validation_contract():
    payload = StrategyScenarioRequest(underlying_price=100, width_pct=0.1, steps=5)
    assert payload.steps == 5

