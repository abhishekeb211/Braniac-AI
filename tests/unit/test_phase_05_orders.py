from datetime import datetime, timezone
from decimal import Decimal
from types import SimpleNamespace
from unittest import mock

import pytest
from fastapi import HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from market_ai.db.models import Asset, OrderExecution, OrderTicket, User
from market_ai.db.models import AuditLog
from services.api.routers.orders import (
    OrderCreateRequest,
    OrderModifyRequest,
    cancel_order,
    get_order_book,
    get_trade_book,
    modify_order,
    place_order,
)


@pytest.mark.asyncio
async def test_place_market_order_executes_and_records_trade():
    db = mock.AsyncMock(spec=AsyncSession)
    user = User(id=9, username="oms_user", role="user", is_active=True)

    asset = mock.MagicMock(spec=Asset)
    asset.id = 21
    asset.internal_symbol = "US_EQ_AAPL"
    asset.display_symbol = "AAPL"
    asset.tick_size = Decimal("0.05")

    asset_res = mock.MagicMock()
    asset_res.scalar_one_or_none.return_value = asset

    duplicate_res = mock.MagicMock()
    duplicate_res.scalar_one_or_none.return_value = None

    def assign_ids(obj):
        if isinstance(obj, OrderTicket) and obj.id is None:
            obj.id = 501
        if isinstance(obj, OrderExecution) and obj.id is None:
            obj.id = 777

    db.add.side_effect = assign_ids
    db.execute.side_effect = [asset_res, duplicate_res]

    payload = OrderCreateRequest(
        symbol="US_EQ_AAPL",
        side="BUY",
        quantity=10,
        order_type="market",
        market_price=195.0,
    )
    response = await place_order(payload=payload, current_user=user, db=db)

    assert response.status == "EXECUTED"
    assert response.filled_quantity == 10
    assert response.remaining_quantity == 0
    assert response.average_price == 195.0
    assert any(isinstance(call.args[0], OrderTicket) for call in db.add.call_args_list)
    assert any(isinstance(call.args[0], OrderExecution) for call in db.add.call_args_list)


@pytest.mark.asyncio
async def test_place_order_rejects_tick_size_mismatch():
    db = mock.AsyncMock(spec=AsyncSession)
    user = User(id=9, username="oms_user", role="user", is_active=True)

    asset = mock.MagicMock(spec=Asset)
    asset.id = 21
    asset.internal_symbol = "US_EQ_AAPL"
    asset.display_symbol = "AAPL"
    asset.tick_size = Decimal("0.05")

    asset_res = mock.MagicMock()
    asset_res.scalar_one_or_none.return_value = asset

    duplicate_res = mock.MagicMock()
    duplicate_res.scalar_one_or_none.return_value = None

    db.execute.side_effect = [asset_res, duplicate_res]

    payload = OrderCreateRequest(
        symbol="US_EQ_AAPL",
        side="BUY",
        quantity=10,
        order_type="limit",
        price=195.03,
        market_price=195.0,
    )

    with pytest.raises(HTTPException) as exc_info:
        await place_order(payload=payload, current_user=user, db=db)
    assert exc_info.value.status_code == 400


@pytest.mark.asyncio
async def test_live_adapter_order_fails_closed_and_audits(monkeypatch):
    db = mock.AsyncMock(spec=AsyncSession)
    user = User(id=10, username="live_user", role="admin", is_active=True)

    asset = mock.MagicMock(spec=Asset)
    asset.id = 22
    asset.internal_symbol = "US_EQ_AAPL"
    asset.display_symbol = "AAPL"
    asset.tick_size = Decimal("0.05")

    asset_res = mock.MagicMock()
    asset_res.scalar_one_or_none.return_value = asset
    db.execute.return_value = asset_res

    monkeypatch.setattr(
        "services.api.routers.orders.get_settings",
        lambda: SimpleNamespace(
            enable_real_money_trading=False,
            live_broker_adapter="none",
        ),
    )

    payload = OrderCreateRequest(
        symbol="US_EQ_AAPL",
        side="BUY",
        quantity=1,
        order_type="market",
        execution_mode="live_adapter",
        live_confirmation=True,
    )

    with pytest.raises(HTTPException) as exc_info:
        await place_order(payload=payload, current_user=user, db=db)

    assert exc_info.value.status_code == 403
    assert any(isinstance(call.args[0], AuditLog) for call in db.add.call_args_list)
    db.commit.assert_awaited()


@pytest.mark.asyncio
async def test_modify_pending_order_and_cancel_order():
    db = mock.AsyncMock(spec=AsyncSession)
    user = User(id=12, username="order_user", role="user", is_active=True)

    order = mock.MagicMock(spec=OrderTicket)
    order.id = 100
    order.user_id = 12
    order.asset_id = 33
    order.side = "BUY"
    order.quantity = 5
    order.order_type = "limit"
    order.product_type = "delivery"
    order.validity = "DAY"
    order.disclosed_quantity = None
    order.price = Decimal("100.0")
    order.trigger_price = None
    order.status = "PENDING"
    order.average_price = None
    order.filled_quantity = 0
    order.remaining_quantity = 5
    order.rejection_reason = None
    order.created_at = datetime.now(timezone.utc)
    order.updated_at = datetime.now(timezone.utc)
    order.executed_at = None
    order.cancelled_at = None

    asset = mock.MagicMock(spec=Asset)
    asset.id = 33
    asset.internal_symbol = "US_EQ_MSFT"
    asset.display_symbol = "MSFT"
    asset.tick_size = Decimal("0.05")

    order_res = mock.MagicMock()
    order_res.scalar_one_or_none.return_value = order
    asset_res = mock.MagicMock()
    asset_res.scalar_one_or_none.return_value = asset

    db.execute.side_effect = [order_res, asset_res]
    modified = await modify_order(
        order_id=100,
        payload=OrderModifyRequest(price=100.05, market_price=101.0),
        current_user=user,
        db=db,
    )
    assert modified.price == 100.05
    assert modified.status in {"PENDING", "EXECUTED"}

    db.execute.side_effect = [order_res, asset_res]
    cancelled = await cancel_order(order_id=100, current_user=user, db=db)
    assert cancelled.status == "CANCELLED"


@pytest.mark.asyncio
async def test_order_and_trade_book_contracts():
    db = mock.AsyncMock(spec=AsyncSession)
    user = User(id=8, username="book_user", role="user", is_active=True)

    order = mock.MagicMock(spec=OrderTicket)
    order.id = 1
    order.user_id = 8
    order.asset_id = 44
    order.side = "SELL"
    order.quantity = 7
    order.order_type = "limit"
    order.product_type = "delivery"
    order.validity = "DAY"
    order.disclosed_quantity = None
    order.price = Decimal("210.0")
    order.trigger_price = None
    order.status = "EXECUTED"
    order.average_price = Decimal("210.0")
    order.filled_quantity = 7
    order.remaining_quantity = 0
    order.rejection_reason = None
    order.created_at = datetime.now(timezone.utc)
    order.updated_at = datetime.now(timezone.utc)
    order.executed_at = datetime.now(timezone.utc)
    order.cancelled_at = None

    trade = mock.MagicMock(spec=OrderExecution)
    trade.id = 77
    trade.order_id = 1
    trade.trade_price = Decimal("210.0")
    trade.trade_quantity = 7
    trade.trade_time = datetime.now(timezone.utc)
    trade.side = "SELL"
    trade.symbol_snapshot = "US_EQ_MSFT"

    order_res = mock.MagicMock()
    order_res.scalars.return_value.all.return_value = [order]
    asset = mock.MagicMock(spec=Asset)
    asset.id = 44
    asset.internal_symbol = "US_EQ_MSFT"
    asset.display_symbol = "MSFT"
    asset_res = mock.MagicMock()
    asset_res.scalar_one_or_none.return_value = asset

    trade_res = mock.MagicMock()
    trade_res.all.return_value = [(trade, order, asset)]

    db.execute.side_effect = [order_res, asset_res, trade_res]

    book = await get_order_book(current_user=user, db=db)
    assert book.orders[0].status == "EXECUTED"

    trades = await get_trade_book(current_user=user, db=db)
    assert trades.trades[0].symbol_snapshot == "US_EQ_MSFT"
