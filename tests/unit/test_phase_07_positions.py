from datetime import datetime, timezone
from unittest import mock

import pytest
from fastapi import HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from market_ai.db.models import Asset, OrderTicket, User
from services.api.routers import portfolio
from services.api.routers.portfolio import (
    PositionActionRequest,
    PositionResponse,
    add_position_stop_loss,
    exit_position,
    portfolio_dashboard,
    reduce_position_quantity,
)


@pytest.mark.asyncio
async def test_portfolio_dashboard_contract_from_positions():
    db = mock.AsyncMock(spec=AsyncSession)
    user = User(id=1, username="pnl_user", role="user", is_active=True)

    positions = [
        PositionResponse(
            symbol="US_EQ_AAPL",
            quantity=10,
            average_price=100.0,
            last_price=110.0,
            unrealized_pnl=100.0,
            realized_pnl=20.0,
            day_pnl=100.0,
            product_type="delivery",
            buy_quantity=10,
            sell_quantity=0,
            net_quantity=10,
        )
    ]

    asset = mock.MagicMock(spec=Asset)
    asset.internal_symbol = "US_EQ_AAPL"
    asset.sector = "Technology"

    asset_res = mock.MagicMock()
    asset_res.scalar_one_or_none.return_value = asset
    db.execute.return_value = asset_res

    with mock.patch.object(portfolio, "_compute_positions", new=mock.AsyncMock(return_value=positions)):
        dashboard = await portfolio_dashboard(current_user=user, db=db)

    assert dashboard.holdings == 1
    assert dashboard.total_pnl == 120.0
    assert "Technology" in dashboard.sector_allocation


@pytest.mark.asyncio
async def test_exit_position_creates_closing_order():
    db = mock.AsyncMock(spec=AsyncSession)
    user = User(id=2, username="exit_user", role="user", is_active=True)

    positions = [
        PositionResponse(
            symbol="US_EQ_MSFT",
            quantity=5,
            average_price=200.0,
            last_price=205.0,
            unrealized_pnl=25.0,
            realized_pnl=0.0,
            day_pnl=25.0,
            product_type="delivery",
            buy_quantity=5,
            sell_quantity=0,
            net_quantity=5,
        )
    ]

    asset = mock.MagicMock(spec=Asset)
    asset.id = 21
    asset.internal_symbol = "US_EQ_MSFT"

    asset_res = mock.MagicMock()
    asset_res.scalar_one_or_none.return_value = asset
    db.execute.return_value = asset_res

    order = mock.MagicMock(spec=OrderTicket)
    order.id = 999

    with (
        mock.patch.object(portfolio, "_compute_positions", new=mock.AsyncMock(return_value=positions)),
        mock.patch.object(portfolio, "_create_executed_order", new=mock.AsyncMock(return_value=order)),
    ):
        result = await exit_position(
            symbol="US_EQ_MSFT",
            payload=PositionActionRequest(market_price=205.0),
            current_user=user,
            db=db,
        )

    assert result["status"] == "exited"
    assert result["order_id"] == 999


@pytest.mark.asyncio
async def test_reduce_position_rejects_excess_quantity():
    db = mock.AsyncMock(spec=AsyncSession)
    user = User(id=3, username="reduce_user", role="user", is_active=True)

    positions = [
        PositionResponse(
            symbol="US_EQ_NVDA",
            quantity=4,
            average_price=300.0,
            last_price=320.0,
            unrealized_pnl=80.0,
            realized_pnl=0.0,
            day_pnl=80.0,
            product_type="delivery",
            buy_quantity=4,
            sell_quantity=0,
            net_quantity=4,
        )
    ]

    with mock.patch.object(portfolio, "_compute_positions", new=mock.AsyncMock(return_value=positions)):
        with pytest.raises(HTTPException) as exc_info:
            await reduce_position_quantity(
                symbol="US_EQ_NVDA",
                payload=PositionActionRequest(quantity=10, market_price=320.0),
                current_user=user,
                db=db,
            )
    assert exc_info.value.status_code == 400


@pytest.mark.asyncio
async def test_add_stop_loss_creates_pending_protective_order():
    db = mock.AsyncMock(spec=AsyncSession)
    user = User(id=4, username="sl_user", role="user", is_active=True)

    positions = [
        PositionResponse(
            symbol="US_EQ_TSLA",
            quantity=2,
            average_price=250.0,
            last_price=255.0,
            unrealized_pnl=10.0,
            realized_pnl=0.0,
            day_pnl=10.0,
            product_type="delivery",
            buy_quantity=2,
            sell_quantity=0,
            net_quantity=2,
        )
    ]

    asset = mock.MagicMock(spec=Asset)
    asset.id = 42
    asset.internal_symbol = "US_EQ_TSLA"

    asset_res = mock.MagicMock()
    asset_res.scalar_one_or_none.return_value = asset
    db.execute.return_value = asset_res

    with mock.patch.object(portfolio, "_compute_positions", new=mock.AsyncMock(return_value=positions)):
        result = await add_position_stop_loss(
            symbol="US_EQ_TSLA",
            payload=PositionActionRequest(market_price=245.0),
            current_user=user,
            db=db,
        )

    assert result["status"] == "stop_loss_added"
