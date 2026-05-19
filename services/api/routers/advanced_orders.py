"""Advanced order workflows: baskets, conditional triggers, brackets, slicing, and one-click mode."""

from __future__ import annotations

import logging
from datetime import datetime, time, timezone
from decimal import Decimal
from typing import Optional
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from market_ai.data.assets.asset_resolver import AssetNotFoundError, resolve_to_record
from market_ai.db.models import (
    AdvancedOrderLeg,
    AdvancedOrderWorkflow,
    Asset,
    OrderExecution,
    OrderTicket,
    User,
    UserPreference,
)
from market_ai.db.session import get_db
from market_ai.security.auth import get_current_user

logger = logging.getLogger(__name__)
router = APIRouter()


class AdvancedLegRequest(BaseModel):
    symbol: str
    side: str = Field(..., pattern="^(BUY|SELL)$")
    quantity: int = Field(..., gt=0)
    order_type: str = Field(..., pattern="^(market|limit|stop_loss_market|stop_loss_limit)$")
    price: Optional[float] = Field(default=None, gt=0)
    trigger_price: Optional[float] = Field(default=None, gt=0)
    market_price: Optional[float] = Field(default=None, gt=0)


class BasketCreateRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=64)
    legs: list[AdvancedLegRequest]
    execute_all: bool = False


class BasketExecuteRequest(BaseModel):
    leg_ids: Optional[list[int]] = None
    market_prices: dict[int, float] = {}


class BasketReorderRequest(BaseModel):
    leg_ids: list[int]


class ConditionalOrderRequest(BaseModel):
    leg: AdvancedLegRequest
    condition_type: str = Field(..., pattern="^(price_above|price_below|percentage_change|volume_spike|indicator_condition|time_condition)$")
    condition_value: Optional[float] = None
    time_value: Optional[str] = None  # HH:MM


class ConditionalEvaluateRequest(BaseModel):
    symbol: str
    current_price: Optional[float] = None
    pct_change: Optional[float] = None
    volume_spike: Optional[float] = None
    indicator_value: Optional[float] = None
    time_now_utc: Optional[str] = None


class BracketRequest(BaseModel):
    symbol: str
    side: str = Field(..., pattern="^(BUY|SELL)$")
    quantity: int = Field(..., gt=0)
    entry_order_type: str = Field("limit", pattern="^(market|limit)$")
    entry_price: Optional[float] = Field(default=None, gt=0)
    market_price: Optional[float] = Field(default=None, gt=0)
    stop_loss: float = Field(..., gt=0)
    target: float = Field(..., gt=0)
    trailing_stop_loss: Optional[float] = Field(default=None, gt=0)


class SlicingRequest(BaseModel):
    symbol: str
    side: str = Field(..., pattern="^(BUY|SELL)$")
    total_quantity: int = Field(..., gt=0)
    slice_quantity: int = Field(..., gt=0)
    delay_seconds: int = Field(0, ge=0, le=300)
    order_type: str = Field("market", pattern="^(market|limit)$")
    price: Optional[float] = Field(default=None, gt=0)
    market_prices: list[float] = []


class OneClickSettingsRequest(BaseModel):
    enabled: bool
    default_quantity: int = Field(1, gt=0)
    default_order_type: str = Field("market", pattern="^(market|limit)$")
    confirmation_required: bool = True


class QuickActionRequest(BaseModel):
    symbol: Optional[str] = None
    quantity: Optional[int] = Field(default=None, gt=0)
    market_price: Optional[float] = Field(default=None, gt=0)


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


async def _create_order(
    *,
    db: AsyncSession,
    user_id: int,
    leg: AdvancedLegRequest,
    asset: Asset,
) -> OrderTicket:
    order = OrderTicket(
        user_id=user_id,
        asset_id=asset.id,
        side=leg.side,
        quantity=leg.quantity,
        order_type=leg.order_type,
        product_type="delivery",
        validity="DAY",
        disclosed_quantity=None,
        price=Decimal(str(leg.price)) if leg.price is not None else None,
        trigger_price=Decimal(str(leg.trigger_price)) if leg.trigger_price is not None else None,
        status="PENDING",
        average_price=None,
        filled_quantity=0,
        remaining_quantity=leg.quantity,
        rejection_reason=None,
        created_at=datetime.now(timezone.utc),
        updated_at=datetime.now(timezone.utc),
    )
    if _should_execute(order, leg.market_price):
        trade_price = float(leg.market_price)
        order.status = "EXECUTED"
        order.average_price = Decimal(str(trade_price))
        order.filled_quantity = order.quantity
        order.remaining_quantity = 0
        order.executed_at = datetime.now(timezone.utc)
    db.add(order)
    await db.flush()

    if order.status == "EXECUTED":
        execution = OrderExecution(
            order_id=order.id,
            trade_price=order.average_price,
            trade_quantity=order.quantity,
            trade_time=datetime.now(timezone.utc),
            side=order.side,
            symbol_snapshot=asset.internal_symbol,
        )
        db.add(execution)

    return order


def _risk_estimate(legs: list[AdvancedLegRequest]) -> dict:
    gross_qty = sum(leg.quantity for leg in legs)
    gross_notional = sum((leg.price or leg.market_price or 0.0) * leg.quantity for leg in legs)
    return {
        "gross_quantity": gross_qty,
        "gross_notional": round(gross_notional, 4),
        "estimated_margin": round(gross_notional * 0.2, 4),
        "combined_estimated_pnl": round(gross_notional * 0.01, 4),
    }


async def _get_one_click_settings(db: AsyncSession, user_id: int) -> dict:
    res = await db.execute(select(UserPreference).where(UserPreference.user_id == user_id))
    pref = res.scalar_one_or_none()
    if pref is None:
        return {"enabled": False, "default_quantity": 1, "default_order_type": "market", "confirmation_required": True}
    prefs = pref.notification_preferences or {}
    one_click = prefs.get("one_click", {})
    return {
        "enabled": bool(one_click.get("enabled", False)),
        "default_quantity": int(one_click.get("default_quantity", 1)),
        "default_order_type": str(one_click.get("default_order_type", "market")),
        "confirmation_required": bool(one_click.get("confirmation_required", True)),
    }


@router.post("/baskets")
async def create_basket(
    payload: BasketCreateRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    if not payload.legs:
        raise HTTPException(status_code=400, detail="Basket must include at least one leg.")

    workflow = AdvancedOrderWorkflow(
        user_id=current_user.id,
        workflow_key=f"basket-{uuid4().hex[:24]}",
        workflow_type="basket",
        status="PENDING",
        payload={"name": payload.name, "execute_all": payload.execute_all},
    )
    db.add(workflow)
    await db.flush()

    created = []
    for idx, leg in enumerate(payload.legs):
        asset = await _load_asset(db, leg.symbol)
        order = await _create_order(db=db, user_id=current_user.id, leg=leg, asset=asset)
        if not payload.execute_all:
            order.status = "PENDING"
            order.filled_quantity = 0
            order.remaining_quantity = order.quantity
            order.average_price = None
            order.executed_at = None
        created.append(order)
        db.add(
            AdvancedOrderLeg(
                workflow_id=workflow.id,
                order_id=order.id,
                leg_label="LEG",
                leg_index=idx,
                status=order.status,
                payload={"symbol": asset.internal_symbol},
            )
        )

    workflow.status = "ACTIVE" if payload.execute_all else "PENDING"
    await db.commit()

    return {
        "workflow_key": workflow.workflow_key,
        "workflow_type": workflow.workflow_type,
        "status": workflow.status,
        "legs": [{"order_id": order.id, "status": order.status} for order in created],
        "risk_preview": _risk_estimate(payload.legs),
    }


@router.post("/baskets/{workflow_key}/execute")
async def execute_basket(
    workflow_key: str,
    payload: BasketExecuteRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    wf_res = await db.execute(
        select(AdvancedOrderWorkflow).where(
            AdvancedOrderWorkflow.workflow_key == workflow_key,
            AdvancedOrderWorkflow.user_id == current_user.id,
            AdvancedOrderWorkflow.workflow_type == "basket",
        )
    )
    workflow = wf_res.scalar_one_or_none()
    if workflow is None:
        raise HTTPException(status_code=404, detail=f"Basket workflow '{workflow_key}' not found.")

    leg_res = await db.execute(select(AdvancedOrderLeg).where(AdvancedOrderLeg.workflow_id == workflow.id))
    legs = leg_res.scalars().all()

    target_leg_ids = set(payload.leg_ids or [leg.id for leg in legs])
    executed = 0
    for leg in legs:
        if leg.id not in target_leg_ids:
            continue
        if leg.order_id is None:
            continue
        order = (await db.execute(select(OrderTicket).where(OrderTicket.id == leg.order_id))).scalar_one_or_none()
        if order is None or order.status != "PENDING":
            continue
        mp = payload.market_prices.get(leg.id)
        if _should_execute(order, mp):
            order.status = "EXECUTED"
            order.average_price = Decimal(str(mp))
            order.filled_quantity = order.quantity
            order.remaining_quantity = 0
            order.executed_at = datetime.now(timezone.utc)
            db.add(
                OrderExecution(
                    order_id=order.id,
                    trade_price=order.average_price,
                    trade_quantity=order.quantity,
                    trade_time=datetime.now(timezone.utc),
                    side=order.side,
                    symbol_snapshot=(leg.payload or {}).get("symbol", "UNKNOWN"),
                )
            )
            leg.status = "EXECUTED"
            executed += 1

    workflow.status = "ACTIVE" if executed else workflow.status
    await db.commit()
    return {"workflow_key": workflow.workflow_key, "executed_legs": executed}


@router.post("/baskets/{workflow_key}/clone")
async def clone_basket(
    workflow_key: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    wf_res = await db.execute(
        select(AdvancedOrderWorkflow).where(
            AdvancedOrderWorkflow.workflow_key == workflow_key,
            AdvancedOrderWorkflow.user_id == current_user.id,
            AdvancedOrderWorkflow.workflow_type == "basket",
        )
    )
    source = wf_res.scalar_one_or_none()
    if source is None:
        raise HTTPException(status_code=404, detail=f"Basket workflow '{workflow_key}' not found.")

    leg_rows = (await db.execute(select(AdvancedOrderLeg).where(AdvancedOrderLeg.workflow_id == source.id))).scalars().all()
    clone = AdvancedOrderWorkflow(
        user_id=current_user.id,
        workflow_key=f"basket-{uuid4().hex[:24]}",
        workflow_type="basket",
        status="PENDING",
        payload=source.payload,
    )
    db.add(clone)
    await db.flush()

    for leg in leg_rows:
        db.add(
            AdvancedOrderLeg(
                workflow_id=clone.id,
                order_id=leg.order_id,
                leg_label=leg.leg_label,
                leg_index=leg.leg_index,
                status="PENDING",
                payload=leg.payload,
            )
        )

    await db.commit()
    return {"status": "cloned", "source": source.workflow_key, "clone": clone.workflow_key}


@router.post("/baskets/{workflow_key}/reorder")
async def reorder_basket(
    workflow_key: str,
    payload: BasketReorderRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    wf_res = await db.execute(
        select(AdvancedOrderWorkflow).where(
            AdvancedOrderWorkflow.workflow_key == workflow_key,
            AdvancedOrderWorkflow.user_id == current_user.id,
            AdvancedOrderWorkflow.workflow_type == "basket",
        )
    )
    workflow = wf_res.scalar_one_or_none()
    if workflow is None:
        raise HTTPException(status_code=404, detail=f"Basket workflow '{workflow_key}' not found.")

    leg_rows = (await db.execute(select(AdvancedOrderLeg).where(AdvancedOrderLeg.workflow_id == workflow.id))).scalars().all()
    leg_by_id = {leg.id: leg for leg in leg_rows}
    if set(payload.leg_ids) != set(leg_by_id.keys()):
        raise HTTPException(status_code=400, detail="Reorder payload must include all basket leg ids exactly once.")

    for idx, leg_id in enumerate(payload.leg_ids):
        leg_by_id[leg_id].leg_index = idx
    await db.commit()
    return {"status": "reordered", "workflow_key": workflow.workflow_key}


@router.post("/conditional")
async def create_conditional_order(
    payload: ConditionalOrderRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    asset = await _load_asset(db, payload.leg.symbol)
    order = await _create_order(db=db, user_id=current_user.id, leg=payload.leg, asset=asset)
    order.status = "PENDING"
    order.filled_quantity = 0
    order.remaining_quantity = order.quantity
    order.average_price = None
    order.executed_at = None

    workflow = AdvancedOrderWorkflow(
        user_id=current_user.id,
        workflow_key=f"conditional-{uuid4().hex[:24]}",
        workflow_type="conditional",
        status="PENDING",
        payload={
            "condition_type": payload.condition_type,
            "condition_value": payload.condition_value,
            "time_value": payload.time_value,
            "symbol": asset.internal_symbol,
        },
    )
    db.add(workflow)
    await db.flush()
    db.add(
        AdvancedOrderLeg(
            workflow_id=workflow.id,
            order_id=order.id,
            leg_label="CONDITIONAL",
            leg_index=0,
            status="PENDING",
            payload={"symbol": asset.internal_symbol},
        )
    )
    await db.commit()
    return {"workflow_key": workflow.workflow_key, "order_id": order.id, "status": workflow.status}


def _condition_match(condition: dict, probe: ConditionalEvaluateRequest) -> bool:
    ctype = condition.get("condition_type")
    cval = condition.get("condition_value")
    if ctype == "price_above":
        return probe.current_price is not None and cval is not None and probe.current_price >= float(cval)
    if ctype == "price_below":
        return probe.current_price is not None and cval is not None and probe.current_price <= float(cval)
    if ctype == "percentage_change":
        return probe.pct_change is not None and cval is not None and abs(probe.pct_change) >= float(cval)
    if ctype == "volume_spike":
        return probe.volume_spike is not None and cval is not None and probe.volume_spike >= float(cval)
    if ctype == "indicator_condition":
        return probe.indicator_value is not None and cval is not None and probe.indicator_value >= float(cval)
    if ctype == "time_condition" and condition.get("time_value"):
        current = probe.time_now_utc or datetime.now(timezone.utc).strftime("%H:%M")
        hh, mm = condition["time_value"].split(":")
        return current >= time(int(hh), int(mm)).strftime("%H:%M")
    return False


@router.post("/conditional/evaluate")
async def evaluate_conditional_orders(
    payload: ConditionalEvaluateRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    wf_rows = (
        await db.execute(
            select(AdvancedOrderWorkflow).where(
                AdvancedOrderWorkflow.user_id == current_user.id,
                AdvancedOrderWorkflow.workflow_type == "conditional",
                AdvancedOrderWorkflow.status.in_(["PENDING", "ACTIVE"]),
            )
        )
    ).scalars().all()

    fired = 0
    for workflow in wf_rows:
        condition = workflow.payload or {}
        if condition.get("symbol") != payload.symbol:
            continue
        if not _condition_match(condition, payload):
            continue
        leg = (
            await db.execute(select(AdvancedOrderLeg).where(AdvancedOrderLeg.workflow_id == workflow.id))
        ).scalar_one_or_none()
        if leg is None or leg.order_id is None:
            continue
        order = (await db.execute(select(OrderTicket).where(OrderTicket.id == leg.order_id))).scalar_one_or_none()
        if order is None or order.status != "PENDING":
            continue

        market_price = payload.current_price
        if market_price is None:
            continue
        if _should_execute(order, market_price):
            order.status = "EXECUTED"
            order.average_price = Decimal(str(market_price))
            order.filled_quantity = order.quantity
            order.remaining_quantity = 0
            order.executed_at = datetime.now(timezone.utc)
            workflow.status = "EXECUTED"
            leg.status = "EXECUTED"
            db.add(
                OrderExecution(
                    order_id=order.id,
                    trade_price=order.average_price,
                    trade_quantity=order.quantity,
                    trade_time=datetime.now(timezone.utc),
                    side=order.side,
                    symbol_snapshot=payload.symbol,
                )
            )
            fired += 1

    await db.commit()
    return {"fired": fired}


@router.post("/brackets")
async def create_bracket_workflow(
    payload: BracketRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    asset = await _load_asset(db, payload.symbol)
    if payload.side == "BUY":
        risk = payload.entry_price - payload.stop_loss if payload.entry_price else (payload.market_price or 0) - payload.stop_loss
        reward = payload.target - (payload.entry_price if payload.entry_price else (payload.market_price or 0))
    else:
        risk = payload.stop_loss - (payload.entry_price if payload.entry_price else (payload.market_price or 0))
        reward = (payload.entry_price if payload.entry_price else (payload.market_price or 0)) - payload.target
    if risk <= 0:
        raise HTTPException(status_code=400, detail="Invalid bracket: stop-loss and entry imply non-positive risk.")

    workflow = AdvancedOrderWorkflow(
        user_id=current_user.id,
        workflow_key=f"bracket-{uuid4().hex[:24]}",
        workflow_type="bracket",
        status="ACTIVE",
        payload={"trailing_stop_loss": payload.trailing_stop_loss},
    )
    db.add(workflow)
    await db.flush()

    entry_leg = AdvancedLegRequest(
        symbol=payload.symbol,
        side=payload.side,
        quantity=payload.quantity,
        order_type=("market" if payload.entry_order_type == "market" else "limit"),
        price=payload.entry_price,
        trigger_price=None,
        market_price=payload.market_price,
    )
    stop_leg = AdvancedLegRequest(
        symbol=payload.symbol,
        side=("SELL" if payload.side == "BUY" else "BUY"),
        quantity=payload.quantity,
        order_type="stop_loss_market",
        price=None,
        trigger_price=payload.stop_loss,
        market_price=None,
    )
    target_leg = AdvancedLegRequest(
        symbol=payload.symbol,
        side=("SELL" if payload.side == "BUY" else "BUY"),
        quantity=payload.quantity,
        order_type="limit",
        price=payload.target,
        trigger_price=None,
        market_price=None,
    )

    for idx, (label, leg_req) in enumerate([("ENTRY", entry_leg), ("STOP_LOSS", stop_leg), ("TARGET", target_leg)]):
        order = await _create_order(db=db, user_id=current_user.id, leg=leg_req, asset=asset)
        if label != "ENTRY":
            order.status = "PENDING"
            order.filled_quantity = 0
            order.remaining_quantity = order.quantity
            order.average_price = None
            order.executed_at = None
        db.add(
            AdvancedOrderLeg(
                workflow_id=workflow.id,
                order_id=order.id,
                leg_label=label,
                leg_index=idx,
                status=order.status,
                payload={"symbol": asset.internal_symbol},
            )
        )

    await db.commit()
    return {
        "workflow_key": workflow.workflow_key,
        "risk_reward_preview": {
            "risk": round(float(risk), 6),
            "reward": round(float(reward), 6),
            "rrr": round(float(reward / risk), 4),
        },
    }


@router.post("/slicing")
async def execute_sliced_order(
    payload: SlicingRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    asset = await _load_asset(db, payload.symbol)
    if payload.slice_quantity > payload.total_quantity:
        raise HTTPException(status_code=400, detail="slice_quantity cannot exceed total_quantity.")

    slices = (payload.total_quantity + payload.slice_quantity - 1) // payload.slice_quantity
    workflow = AdvancedOrderWorkflow(
        user_id=current_user.id,
        workflow_key=f"slice-{uuid4().hex[:24]}",
        workflow_type="slicing",
        status="ACTIVE",
        payload={
            "total_quantity": payload.total_quantity,
            "slice_quantity": payload.slice_quantity,
            "delay_seconds": payload.delay_seconds,
            "slices": slices,
        },
    )
    db.add(workflow)
    await db.flush()

    created = 0
    failed = 0
    qty_remaining = payload.total_quantity
    for idx in range(slices):
        leg_qty = min(payload.slice_quantity, qty_remaining)
        qty_remaining -= leg_qty
        market_price = payload.market_prices[idx] if idx < len(payload.market_prices) else None
        leg = AdvancedLegRequest(
            symbol=payload.symbol,
            side=payload.side,
            quantity=leg_qty,
            order_type=payload.order_type,
            price=payload.price,
            trigger_price=None,
            market_price=market_price,
        )
        order = await _create_order(db=db, user_id=current_user.id, leg=leg, asset=asset)
        if market_price is None:
            order.status = "REJECTED"
            order.rejection_reason = "Slice execution market price unavailable."
            failed += 1
        else:
            created += 1
        db.add(
            AdvancedOrderLeg(
                workflow_id=workflow.id,
                order_id=order.id,
                leg_label="SLICE",
                leg_index=idx,
                status=order.status,
                payload={"delay_seconds": payload.delay_seconds},
            )
        )

    workflow.status = "PARTIAL" if failed else "EXECUTED"
    await db.commit()
    return {
        "workflow_key": workflow.workflow_key,
        "slices_total": slices,
        "slices_executed": created,
        "slices_failed": failed,
    }


@router.get("/one-click/settings")
async def get_one_click_settings(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return await _get_one_click_settings(db, current_user.id)


@router.post("/one-click/settings")
async def update_one_click_settings(
    payload: OneClickSettingsRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    res = await db.execute(select(UserPreference).where(UserPreference.user_id == current_user.id))
    pref = res.scalar_one_or_none()
    if pref is None:
        pref = UserPreference(user_id=current_user.id)
        db.add(pref)

    notification_preferences = pref.notification_preferences or {}
    notification_preferences["one_click"] = payload.model_dump()
    pref.notification_preferences = notification_preferences
    await db.commit()
    return payload.model_dump()


async def _quick_order(
    *,
    side: str,
    payload: QuickActionRequest,
    current_user: User,
    db: AsyncSession,
):
    settings = await _get_one_click_settings(db, current_user.id)
    if not settings["enabled"]:
        raise HTTPException(status_code=403, detail="One-click mode is disabled.")
    if settings["confirmation_required"]:
        raise HTTPException(status_code=400, detail="One-click safety check failed: confirmation_required is enabled.")
    if not payload.symbol:
        raise HTTPException(status_code=400, detail="symbol is required for quick actions.")

    asset = await _load_asset(db, payload.symbol)
    qty = payload.quantity or settings["default_quantity"]
    leg = AdvancedLegRequest(
        symbol=payload.symbol,
        side=side,
        quantity=qty,
        order_type=settings["default_order_type"],
        price=None,
        trigger_price=None,
        market_price=payload.market_price,
    )
    order = await _create_order(db=db, user_id=current_user.id, leg=leg, asset=asset)
    await db.commit()
    return {"order_id": order.id, "status": order.status, "symbol": asset.internal_symbol, "side": side}


@router.post("/one-click/buy")
async def quick_buy(
    payload: QuickActionRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return await _quick_order(side="BUY", payload=payload, current_user=current_user, db=db)


@router.post("/one-click/sell")
async def quick_sell(
    payload: QuickActionRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return await _quick_order(side="SELL", payload=payload, current_user=current_user, db=db)


@router.post("/one-click/cancel-all")
async def quick_cancel_all(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    settings = await _get_one_click_settings(db, current_user.id)
    if not settings["enabled"]:
        raise HTTPException(status_code=403, detail="One-click mode is disabled.")

    pending = (
        await db.execute(
            select(OrderTicket).where(OrderTicket.user_id == current_user.id, OrderTicket.status == "PENDING")
        )
    ).scalars().all()
    for order in pending:
        order.status = "CANCELLED"
        order.cancelled_at = datetime.now(timezone.utc)
        order.updated_at = datetime.now(timezone.utc)
    await db.commit()
    return {"cancelled": len(pending)}
