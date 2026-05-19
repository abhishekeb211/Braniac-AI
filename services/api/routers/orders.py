"""Order management router for order placement, book views, and lifecycle actions."""

from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from config.settings import get_settings
from market_ai.data.assets.asset_resolver import AssetNotFoundError, resolve_to_record
from market_ai.db.models import Asset, AuditLog, OrderExecution, OrderTicket, User
from market_ai.db.session import get_db
from market_ai.execution.broker_adapter import BrokerOrderRequest, LiveExecutionUnavailable, get_broker_adapter
from market_ai.security.auth import get_current_user

logger = logging.getLogger(__name__)
router = APIRouter()

ORDER_TYPES = {"market", "limit", "stop_loss_market", "stop_loss_limit"}
ORDER_SIDES = {"BUY", "SELL"}
ORDER_STATUSES = {"PENDING", "EXECUTED", "CANCELLED", "REJECTED"}


class OrderCreateRequest(BaseModel):
    symbol: str
    side: str = Field(..., pattern="^(BUY|SELL)$")
    quantity: int = Field(..., gt=0)
    order_type: str = Field(..., pattern="^(market|limit|stop_loss_market|stop_loss_limit)$")
    product_type: str = Field("delivery", max_length=16)
    validity: str = Field("DAY", max_length=16)
    disclosed_quantity: Optional[int] = Field(default=None, ge=0)
    price: Optional[float] = Field(default=None, gt=0)
    trigger_price: Optional[float] = Field(default=None, gt=0)
    market_price: Optional[float] = Field(default=None, gt=0)
    confirmation_toggle: bool = False
    confirm_duplicate: bool = False
    execution_mode: str = Field("simulated", pattern="^(paper|simulated|live_adapter)$")
    live_confirmation: bool = False


class OrderModifyRequest(BaseModel):
    quantity: Optional[int] = Field(default=None, gt=0)
    price: Optional[float] = Field(default=None, gt=0)
    trigger_price: Optional[float] = Field(default=None, gt=0)
    market_price: Optional[float] = Field(default=None, gt=0)
    confirmation_toggle: bool = False


class OrderResponse(BaseModel):
    id: int
    user_id: int
    asset_id: int
    symbol: str
    side: str
    quantity: int
    order_type: str
    product_type: str
    validity: str
    disclosed_quantity: Optional[int]
    price: Optional[float]
    trigger_price: Optional[float]
    status: str
    average_price: Optional[float]
    filled_quantity: int
    remaining_quantity: int
    rejection_reason: Optional[str]
    created_at: datetime
    updated_at: datetime
    executed_at: Optional[datetime]
    cancelled_at: Optional[datetime]
    warnings: list[str] = []


class OrderExecutionResponse(BaseModel):
    id: int
    order_id: int
    trade_price: float
    trade_quantity: int
    trade_time: datetime
    side: str
    symbol_snapshot: str


class OrderBookResponse(BaseModel):
    orders: list[OrderResponse]


class TradeBookResponse(BaseModel):
    trades: list[OrderExecutionResponse]


async def _load_asset(db: AsyncSession, symbol: str) -> Asset:
    try:
        record = resolve_to_record(symbol)
    except AssetNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc))

    result = await db.execute(select(Asset).where(Asset.internal_symbol == record["internal_symbol"]))
    asset = result.scalar_one_or_none()
    if asset is None:
        raise HTTPException(status_code=404, detail=f"Asset '{record['internal_symbol']}' not found.")
    return asset


async def _load_order(order_id: int, db: AsyncSession) -> OrderTicket:
    result = await db.execute(select(OrderTicket).where(OrderTicket.id == order_id))
    order = result.scalar_one_or_none()
    if order is None:
        raise HTTPException(status_code=404, detail=f"Order {order_id} not found.")
    return order


def _decimal(value: Optional[float]) -> Optional[Decimal]:
    if value is None:
        return None
    try:
        return Decimal(str(value))
    except (InvalidOperation, TypeError) as exc:
        raise HTTPException(status_code=400, detail=f"Invalid numeric value: {value}") from exc


def _tick_valid(value: Optional[float], tick_size: Optional[float]) -> bool:
    if value is None or tick_size in (None, 0):
        return True
    scaled = Decimal(str(value)) / Decimal(str(tick_size))
    return scaled == scaled.to_integral_value()


def _duplicate_order_warning(order: OrderTicket) -> str:
    return f"Duplicate order detected for {order.asset_id}/{order.side}/{order.order_type}."


def _should_execute(order: OrderTicket, market_price: Optional[float]) -> bool:
    if market_price is None:
        return False
    mp = float(market_price)
    if order.order_type == "market":
        return True
    if order.order_type == "limit" and order.price is not None:
        price = float(order.price)
        return (order.side == "BUY" and price >= mp) or (order.side == "SELL" and price <= mp)
    if order.order_type == "stop_loss_market" and order.trigger_price is not None:
        trigger = float(order.trigger_price)
        return (order.side == "BUY" and mp >= trigger) or (order.side == "SELL" and mp <= trigger)
    if order.order_type == "stop_loss_limit" and order.trigger_price is not None and order.price is not None:
        trigger = float(order.trigger_price)
        price = float(order.price)
        triggered = (order.side == "BUY" and mp >= trigger) or (order.side == "SELL" and mp <= trigger)
        limit_ok = (order.side == "BUY" and price >= mp) or (order.side == "SELL" and price <= mp)
        return triggered and limit_ok
    return False


async def _reject_or_route_live_adapter(
    payload: OrderCreateRequest,
    asset: Asset,
    current_user: User,
    db: AsyncSession,
) -> None:
    settings = get_settings()
    audit = AuditLog(
        user_id=current_user.id,
        action="live_order_route_attempt",
        entity_type="order",
        entity_id=asset.internal_symbol,
        payload={
            "execution_mode": payload.execution_mode,
            "side": payload.side,
            "quantity": payload.quantity,
            "order_type": payload.order_type,
            "adapter": settings.live_broker_adapter,
        },
        outcome="denied",
    )
    db.add(audit)

    if current_user.role not in {"admin", "trader"}:
        await db.commit()
        raise HTTPException(status_code=403, detail="Live adapter orders require an approved trading role.")
    if not payload.live_confirmation:
        await db.commit()
        raise HTTPException(status_code=400, detail="Live adapter orders require live_confirmation=true.")
    if not settings.enable_real_money_trading:
        await db.commit()
        raise HTTPException(status_code=403, detail="Real-money trading guardrails are not enabled.")

    adapter = get_broker_adapter(settings.live_broker_adapter)
    try:
        await adapter.submit_order(
            BrokerOrderRequest(
                user_id=current_user.id,
                symbol=asset.internal_symbol,
                side=payload.side,
                quantity=payload.quantity,
                order_type=payload.order_type,
                product_type=payload.product_type,
                validity=payload.validity,
                price=payload.price,
                trigger_price=payload.trigger_price,
            )
        )
    except LiveExecutionUnavailable as exc:
        await db.commit()
        raise HTTPException(status_code=501, detail=str(exc)) from exc


async def _serialize_order(order: OrderTicket, symbol: str, warnings: Optional[list[str]] = None) -> OrderResponse:
    return OrderResponse(
        id=order.id,
        user_id=order.user_id,
        asset_id=order.asset_id,
        symbol=symbol,
        side=order.side,
        quantity=order.quantity,
        order_type=order.order_type,
        product_type=order.product_type,
        validity=order.validity,
        disclosed_quantity=order.disclosed_quantity,
        price=float(order.price) if order.price is not None else None,
        trigger_price=float(order.trigger_price) if order.trigger_price is not None else None,
        status=order.status,
        average_price=float(order.average_price) if order.average_price is not None else None,
        filled_quantity=order.filled_quantity,
        remaining_quantity=order.remaining_quantity,
        rejection_reason=order.rejection_reason,
        created_at=order.created_at,
        updated_at=order.updated_at,
        executed_at=order.executed_at,
        cancelled_at=order.cancelled_at,
        warnings=warnings or [],
    )


@router.post("/place", response_model=OrderResponse, status_code=201)
async def place_order(
    payload: OrderCreateRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    asset = await _load_asset(db, payload.symbol)
    market_price = payload.market_price
    warnings: list[str] = []

    if payload.execution_mode == "live_adapter":
        await _reject_or_route_live_adapter(payload, asset, current_user, db)

    if payload.quantity > 10000 and not payload.confirmation_toggle:
        raise HTTPException(status_code=400, detail="Large orders require confirmation_toggle=true.")

    if payload.disclosed_quantity is not None and payload.disclosed_quantity > payload.quantity:
        raise HTTPException(status_code=400, detail="Disclosed quantity cannot exceed total quantity.")

    if payload.order_type in {"limit", "stop_loss_limit"} and payload.price is None:
        raise HTTPException(status_code=400, detail="Limit orders require a price.")
    if payload.order_type in {"stop_loss_market", "stop_loss_limit"} and payload.trigger_price is None:
        raise HTTPException(status_code=400, detail="Stop-loss orders require a trigger price.")

    if not _tick_valid(payload.price, float(asset.tick_size) if asset.tick_size is not None else None):
        raise HTTPException(status_code=400, detail="Price does not comply with tick size.")
    if not _tick_valid(payload.trigger_price, float(asset.tick_size) if asset.tick_size is not None else None):
        raise HTTPException(status_code=400, detail="Trigger price does not comply with tick size.")

    if market_price is not None:
        market = float(market_price)
        if payload.price is not None and abs(float(payload.price) - market) / market > 0.2:
            raise HTTPException(status_code=400, detail="Price violates circuit-limit validation.")
        if payload.trigger_price is not None and abs(float(payload.trigger_price) - market) / market > 0.2:
            raise HTTPException(status_code=400, detail="Trigger price violates circuit-limit validation.")

    duplicate_res = await db.execute(
        select(OrderTicket).where(
            OrderTicket.user_id == current_user.id,
            OrderTicket.asset_id == asset.id,
            OrderTicket.side == payload.side,
            OrderTicket.quantity == payload.quantity,
            OrderTicket.order_type == payload.order_type,
            OrderTicket.status.in_(["PENDING", "EXECUTED"]),
            OrderTicket.created_at >= datetime.now(timezone.utc) - timedelta(minutes=5),
        )
    )
    duplicate = duplicate_res.scalar_one_or_none()
    if duplicate is not None and not payload.confirm_duplicate:
        raise HTTPException(status_code=409, detail=_duplicate_order_warning(duplicate))
    if duplicate is not None:
        warnings.append(_duplicate_order_warning(duplicate))

    order = OrderTicket(
        user_id=current_user.id,
        asset_id=asset.id,
        side=payload.side,
        quantity=payload.quantity,
        order_type=payload.order_type,
        product_type=payload.product_type,
        validity=payload.validity,
        disclosed_quantity=payload.disclosed_quantity,
        price=_decimal(payload.price),
        trigger_price=_decimal(payload.trigger_price),
        status="PENDING",
        average_price=None,
        filled_quantity=0,
        remaining_quantity=payload.quantity,
        rejection_reason=None,
        created_at=datetime.now(timezone.utc),
        updated_at=datetime.now(timezone.utc),
    )

    if payload.quantity > 5000:
        warnings.append("Large order confirmation recommended.")

    if _should_execute(order, market_price):
        trade_price = float(market_price)
        order.status = "EXECUTED"
        order.average_price = Decimal(str(trade_price))
        order.filled_quantity = order.quantity
        order.remaining_quantity = 0
        order.executed_at = datetime.now(timezone.utc)
        execution = OrderExecution(
            trade_price=Decimal(str(trade_price)),
            trade_quantity=order.quantity,
            trade_time=datetime.now(timezone.utc),
            side=order.side,
            symbol_snapshot=asset.internal_symbol,
        )
        order.executions.append(execution)
        db.add(execution)
    db.add(order)
    await db.commit()
    await db.refresh(order)
    return await _serialize_order(order, asset.internal_symbol, warnings)


@router.get("/book", response_model=OrderBookResponse)
async def get_order_book(
    status: Optional[str] = Query(None, pattern="^(PENDING|EXECUTED|CANCELLED|REJECTED)$"),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    stmt = select(OrderTicket).where(OrderTicket.user_id == current_user.id)
    if status:
        stmt = stmt.where(OrderTicket.status == status)
    stmt = stmt.order_by(desc(OrderTicket.created_at))
    orders = (await db.execute(stmt)).scalars().all()
    responses = []
    for order in orders:
        asset_res = await db.execute(select(Asset).where(Asset.id == order.asset_id))
        asset = asset_res.scalar_one_or_none()
        if asset is None:
            continue
        responses.append(await _serialize_order(order, asset.internal_symbol))
    return OrderBookResponse(orders=responses)


@router.get("/trades", response_model=TradeBookResponse)
async def get_trade_book(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    stmt = (
        select(OrderExecution, OrderTicket, Asset)
        .join(OrderTicket, OrderExecution.order_id == OrderTicket.id)
        .join(Asset, OrderTicket.asset_id == Asset.id)
        .where(OrderTicket.user_id == current_user.id)
        .order_by(desc(OrderExecution.trade_time))
    )
    rows = (await db.execute(stmt)).all()
    trades = [
        OrderExecutionResponse(
            id=execution.id,
            order_id=execution.order_id,
            trade_price=float(execution.trade_price),
            trade_quantity=execution.trade_quantity,
            trade_time=execution.trade_time,
            side=execution.side,
            symbol_snapshot=execution.symbol_snapshot,
        )
        for execution, _, _ in rows
    ]
    return TradeBookResponse(trades=trades)


@router.patch("/{order_id}", response_model=OrderResponse)
async def modify_order(
    order_id: int,
    payload: OrderModifyRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    order = await _load_order(order_id, db)
    if order.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not enough permissions")
    if order.status != "PENDING":
        raise HTTPException(status_code=400, detail="Only pending orders can be modified.")

    asset_res = await db.execute(select(Asset).where(Asset.id == order.asset_id))
    asset = asset_res.scalar_one_or_none()
    if asset is None:
        raise HTTPException(status_code=404, detail=f"Asset {order.asset_id} not found.")

    if payload.quantity is not None:
        if payload.quantity > 10000 and not payload.confirmation_toggle:
            raise HTTPException(status_code=400, detail="Large orders require confirmation_toggle=true.")
        order.quantity = payload.quantity
        order.remaining_quantity = payload.quantity
    if payload.price is not None:
        if not _tick_valid(payload.price, float(asset.tick_size) if asset.tick_size is not None else None):
            raise HTTPException(status_code=400, detail="Price does not comply with tick size.")
        order.price = _decimal(payload.price)
    if payload.trigger_price is not None:
        if not _tick_valid(payload.trigger_price, float(asset.tick_size) if asset.tick_size is not None else None):
            raise HTTPException(status_code=400, detail="Trigger price does not comply with tick size.")
        order.trigger_price = _decimal(payload.trigger_price)

    market_price = payload.market_price
    if market_price is not None:
        market = float(market_price)
        if order.price is not None and abs(float(order.price) - market) / market > 0.2:
            raise HTTPException(status_code=400, detail="Price violates circuit-limit validation.")
        if order.trigger_price is not None and abs(float(order.trigger_price) - market) / market > 0.2:
            raise HTTPException(status_code=400, detail="Trigger price violates circuit-limit validation.")
        if _should_execute(order, market_price):
            order.status = "EXECUTED"
            order.average_price = Decimal(str(market))
            order.filled_quantity = order.quantity
            order.remaining_quantity = 0
            order.executed_at = datetime.now(timezone.utc)
            execution = OrderExecution(
                order_id=order.id,
                trade_price=Decimal(str(market)),
                trade_quantity=order.quantity,
                trade_time=datetime.now(timezone.utc),
                side=order.side,
                symbol_snapshot=asset.internal_symbol,
            )
            db.add(execution)

    order.updated_at = datetime.now(timezone.utc)
    await db.commit()
    await db.refresh(order)
    return await _serialize_order(order, asset.internal_symbol)


@router.post("/{order_id}/cancel", response_model=OrderResponse)
async def cancel_order(
    order_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    order = await _load_order(order_id, db)
    if order.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not enough permissions")
    if order.status != "PENDING":
        raise HTTPException(status_code=400, detail="Only pending orders can be cancelled.")

    asset_res = await db.execute(select(Asset).where(Asset.id == order.asset_id))
    asset = asset_res.scalar_one_or_none()
    if asset is None:
        raise HTTPException(status_code=404, detail=f"Asset {order.asset_id} not found.")

    order.status = "CANCELLED"
    order.cancelled_at = datetime.now(timezone.utc)
    order.updated_at = datetime.now(timezone.utc)
    await db.commit()
    await db.refresh(order)
    return await _serialize_order(order, asset.internal_symbol)


@router.post("/{order_id}/exit", response_model=OrderResponse)
async def exit_order_position(
    order_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    order = await _load_order(order_id, db)
    if order.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not enough permissions")
    if order.status != "EXECUTED":
        raise HTTPException(status_code=400, detail="Only executed orders can be exited.")

    asset_res = await db.execute(select(Asset).where(Asset.id == order.asset_id))
    asset = asset_res.scalar_one_or_none()
    if asset is None:
        raise HTTPException(status_code=404, detail=f"Asset {order.asset_id} not found.")

    opposite_side = "SELL" if order.side == "BUY" else "BUY"
    exit_order = OrderTicket(
        user_id=current_user.id,
        asset_id=order.asset_id,
        side=opposite_side,
        quantity=order.filled_quantity,
        order_type="market",
        product_type=order.product_type,
        validity="DAY",
        price=None,
        trigger_price=None,
        status="PENDING",
        filled_quantity=0,
        remaining_quantity=order.filled_quantity,
        created_at=datetime.now(timezone.utc),
        updated_at=datetime.now(timezone.utc),
    )
    db.add(exit_order)
    await db.commit()
    await db.refresh(exit_order)
    return await _serialize_order(exit_order, asset.internal_symbol)


@router.post("/{order_id}/reverse", response_model=OrderResponse)
async def reverse_order_position(
    order_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    order = await _load_order(order_id, db)
    if order.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not enough permissions")
    if order.status != "EXECUTED":
        raise HTTPException(status_code=400, detail="Only executed orders can be reversed.")

    asset_res = await db.execute(select(Asset).where(Asset.id == order.asset_id))
    asset = asset_res.scalar_one_or_none()
    if asset is None:
        raise HTTPException(status_code=404, detail=f"Asset {order.asset_id} not found.")

    opposite_side = "SELL" if order.side == "BUY" else "BUY"
    reverse_order = OrderTicket(
        user_id=current_user.id,
        asset_id=order.asset_id,
        side=opposite_side,
        quantity=max(order.filled_quantity * 2, 1),
        order_type="market",
        product_type=order.product_type,
        validity="DAY",
        price=None,
        trigger_price=None,
        status="PENDING",
        filled_quantity=0,
        remaining_quantity=max(order.filled_quantity * 2, 1),
        created_at=datetime.now(timezone.utc),
        updated_at=datetime.now(timezone.utc),
    )
    db.add(reverse_order)
    await db.commit()
    await db.refresh(reverse_order)
    return await _serialize_order(reverse_order, asset.internal_symbol)
