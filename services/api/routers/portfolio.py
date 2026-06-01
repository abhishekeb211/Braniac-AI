"""
Portfolio and Watchlist router.
"""

from __future__ import annotations

import logging
from datetime import datetime, timezone, timedelta
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import desc, delete, select

from market_ai.db.session import get_db
from market_ai.data.assets.asset_resolver import AssetNotFoundError, resolve_to_record
from market_ai.db.models import Asset, AuditLog, OhlcvBar, OrderExecution, OrderTicket, PaperTrade, Prediction, User, Watchlist, WatchlistItem
from market_ai.portfolio.analytics import compute_analytics
from market_ai.portfolio.position_ledger import load_position_snapshots
from market_ai.security.auth import get_current_user

logger = logging.getLogger(__name__)
router = APIRouter()


class WatchlistCreateRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=64)
    user_id: Optional[int] = None
    is_default: bool = False
    cloud_sync_enabled: bool = True


class WatchlistRenameRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=64)


class WatchlistAddItemRequest(BaseModel):
    symbol: str


class WatchlistReorderRequest(BaseModel):
    asset_ids: list[int]


class WatchlistItemResponse(BaseModel):
    asset_id: int
    internal_symbol: str
    display_symbol: str
    position: int
    last_price: float | None = None
    change: float | None = None
    percentage_change: float | None = None
    volume: float | None = None
    open_interest: float | None = None
    day_high: float | None = None
    day_low: float | None = None


class WatchlistResponse(BaseModel):
    id: int
    user_id: int | None
    name: str
    is_default: bool
    cloud_sync_enabled: bool
    created_at: datetime
    updated_at: datetime
    items: list[WatchlistItemResponse]


class PositionResponse(BaseModel):
    symbol: str
    quantity: int
    average_price: float
    last_price: float
    unrealized_pnl: float
    realized_pnl: float
    day_pnl: float
    product_type: str
    buy_quantity: int
    sell_quantity: int
    net_quantity: int


class PortfolioDashboardResponse(BaseModel):
    holdings: int
    current_value: float
    invested_value: float
    total_pnl: float
    day_pnl: float
    percentage_return: float
    sector_allocation: dict[str, float]
    asset_allocation: dict[str, float]


class PositionActionRequest(BaseModel):
    quantity: int | None = Field(default=None, gt=0)
    market_price: float = Field(..., gt=0)
    product_type: str = "delivery"


def _effective_user_id(user_id: Optional[int]) -> int:
    return user_id if user_id is not None else 1


async def _latest_price(db: AsyncSession, asset_id: int) -> float:
    bar = (
        await db.execute(
            select(OhlcvBar)
            .where(OhlcvBar.asset_id == asset_id, OhlcvBar.interval == "1d")
            .order_by(desc(OhlcvBar.time))
            .limit(1)
        )
    ).scalar_one_or_none()
    return float(bar.close) if bar and bar.close is not None else 0.0


async def _create_executed_order(
    *,
    db: AsyncSession,
    user_id: int,
    asset: Asset,
    side: str,
    quantity: int,
    market_price: float,
    product_type: str,
) -> OrderTicket:
    order = OrderTicket(
        user_id=user_id,
        asset_id=asset.id,
        side=side,
        quantity=quantity,
        order_type="market",
        product_type=product_type,
        validity="DAY",
        status="EXECUTED",
        average_price=market_price,
        filled_quantity=quantity,
        remaining_quantity=0,
        created_at=datetime.now(),
        updated_at=datetime.now(),
        executed_at=datetime.now(),
    )
    db.add(order)
    await db.flush()
    db.add(
        OrderExecution(
            order_id=order.id,
            trade_price=market_price,
            trade_quantity=quantity,
            trade_time=datetime.now(),
            side=side,
            symbol_snapshot=asset.internal_symbol,
        )
    )
    return order


async def _compute_positions(db: AsyncSession, user_id: int) -> list[PositionResponse]:
    snapshots = await load_position_snapshots(db, user_id)
    return [
        PositionResponse(
            symbol=snapshot.symbol,
            quantity=snapshot.quantity,
            average_price=float(snapshot.average_price),
            last_price=float(snapshot.last_price),
            unrealized_pnl=float(snapshot.unrealized_pnl),
            realized_pnl=float(snapshot.realized_pnl),
            day_pnl=float(snapshot.day_pnl),
            product_type=snapshot.product_type,
            buy_quantity=snapshot.buy_quantity,
            sell_quantity=snapshot.sell_quantity,
            net_quantity=snapshot.net_quantity,
        )
        for snapshot in snapshots
    ]


def _audit_position_action(db: AsyncSession, user_id: int, action: str, symbol: str, payload: dict) -> None:
    db.add(
        AuditLog(
            user_id=user_id,
            action=action,
            entity_type="position",
            entity_id=symbol,
            payload=payload,
            outcome="success",
        )
    )


async def _build_item_snapshot(db: AsyncSession, item: WatchlistItem) -> WatchlistItemResponse:
    asset = (
        await db.execute(select(Asset).where(Asset.id == item.asset_id))
    ).scalar_one_or_none()
    if asset is None:
        raise HTTPException(status_code=404, detail=f"Asset id {item.asset_id} not found for watchlist item.")

    bars = (
        await db.execute(
            select(OhlcvBar)
            .where(OhlcvBar.asset_id == asset.id, OhlcvBar.interval == "1d")
            .order_by(desc(OhlcvBar.time))
            .limit(2)
        )
    ).scalars().all()

    last_price = float(bars[0].close) if bars and bars[0].close is not None else None
    prev_close = float(bars[1].close) if len(bars) > 1 and bars[1].close is not None else last_price
    change = (last_price - prev_close) if last_price is not None and prev_close is not None else None
    pct = (change / prev_close * 100.0) if change is not None and prev_close not in (None, 0) else None

    return WatchlistItemResponse(
        asset_id=asset.id,
        internal_symbol=asset.internal_symbol,
        display_symbol=asset.display_symbol,
        position=item.position,
        last_price=last_price,
        change=change,
        percentage_change=pct,
        volume=float(bars[0].volume) if bars and bars[0].volume is not None else None,
        open_interest=None,
        day_high=float(bars[0].high) if bars and bars[0].high is not None else None,
        day_low=float(bars[0].low) if bars and bars[0].low is not None else None,
    )


async def _build_watchlist_response(db: AsyncSession, watchlist: Watchlist) -> WatchlistResponse:
    items = (
        await db.execute(
            select(WatchlistItem)
            .where(WatchlistItem.watchlist_id == watchlist.id)
            .order_by(WatchlistItem.position.asc(), WatchlistItem.created_at.asc())
        )
    ).scalars().all()
    snapshots = [await _build_item_snapshot(db, item) for item in items]
    return WatchlistResponse(
        id=watchlist.id,
        user_id=watchlist.user_id,
        name=watchlist.name,
        is_default=watchlist.is_default,
        cloud_sync_enabled=watchlist.cloud_sync_enabled,
        created_at=watchlist.created_at,
        updated_at=watchlist.updated_at,
        items=snapshots,
    )


@router.get("/summary")
async def get_portfolio_summary(db: AsyncSession = Depends(get_db)):
    """
    Get an aggregate summary of signals across all active assets.
    """
    # 1. Fetch all active assets
    result = await db.execute(
        select(Asset).where(Asset.active == True)
    )
    assets = result.scalars().all()
    
    if not assets:
        return {"pulse_index": 50, "total_assets": 0, "signals": {}}

    # 2. Fetch latest predictions for these assets
    # We'll use the PredictionAgent logic
    predictions = []
    bullish_count = 0
    total_valid = 0
    
    for asset in assets:
        pred_stmt = (
            select(Prediction)
            .where(Prediction.asset_id == asset.id)
            .order_by(Prediction.prediction_date.desc())
            .limit(1)
        )
        pred_res = await db.execute(pred_stmt)
        pred = pred_res.scalar_one_or_none()
        
        if pred:
            total_valid += 1
            if pred.signal == "BUY":
                bullish_count += 1
            elif pred.signal == "SELL":
                # For simplicity, SELL is 0, BUY is 1, HOLD is 0.5
                pass 
            
            predictions.append({
                "symbol": asset.internal_symbol,
                "display_name": asset.display_symbol,
                "asset_type": asset.asset_type,
                "signal": pred.signal,
                "confidence": float(pred.confidence) if pred.confidence else 0,
                "prob": float(pred.direction_prob) if pred.direction_prob else 0.5
            })

    # 3. Calculate "Market Pulse Index" (0-100)
    # Based on directional probability average
    if total_valid > 0:
        avg_prob = sum(p["prob"] for p in predictions) / total_valid
        pulse_index = round(avg_prob * 100, 1)
    else:
        pulse_index = 50.0

    return {
        "pulse_index": pulse_index,
        "total_assets": len(assets),
        "analysed_assets": total_valid,
        "bullish_ratio": round(bullish_count / total_valid, 2) if total_valid > 0 else 0,
        "watchlist": predictions
    }


@router.get("/watchlists", response_model=list[WatchlistResponse])
async def list_watchlists(user_id: Optional[int] = None, db: AsyncSession = Depends(get_db)):
    owner_id = _effective_user_id(user_id)
    watchlists = (
        await db.execute(
            select(Watchlist)
            .where(Watchlist.user_id == owner_id)
            .order_by(desc(Watchlist.is_default), Watchlist.updated_at.desc())
        )
    ).scalars().all()
    return [await _build_watchlist_response(db, watchlist) for watchlist in watchlists]


@router.post("/watchlists", response_model=WatchlistResponse, status_code=201)
async def create_watchlist(payload: WatchlistCreateRequest, db: AsyncSession = Depends(get_db)):
    owner_id = _effective_user_id(payload.user_id)
    existing = (
        await db.execute(
            select(Watchlist).where(Watchlist.user_id == owner_id, Watchlist.name == payload.name)
        )
    ).scalar_one_or_none()
    if existing is not None:
        raise HTTPException(status_code=409, detail=f"Watchlist '{payload.name}' already exists.")

    if payload.is_default:
        current_defaults = (
            await db.execute(
                select(Watchlist).where(Watchlist.user_id == owner_id, Watchlist.is_default.is_(True))
            )
        ).scalars().all()
        for current in current_defaults:
            current.is_default = False

    watchlist = Watchlist(
        user_id=owner_id,
        name=payload.name,
        is_default=payload.is_default,
        cloud_sync_enabled=payload.cloud_sync_enabled,
    )
    db.add(watchlist)
    await db.commit()
    await db.refresh(watchlist)
    return await _build_watchlist_response(db, watchlist)


@router.patch("/watchlists/{watchlist_id}", response_model=WatchlistResponse)
async def rename_watchlist(watchlist_id: int, payload: WatchlistRenameRequest, db: AsyncSession = Depends(get_db)):
    watchlist = (
        await db.execute(select(Watchlist).where(Watchlist.id == watchlist_id))
    ).scalar_one_or_none()
    if watchlist is None:
        raise HTTPException(status_code=404, detail=f"Watchlist id {watchlist_id} not found.")

    watchlist.name = payload.name
    await db.commit()
    await db.refresh(watchlist)
    return await _build_watchlist_response(db, watchlist)


@router.delete("/watchlists/{watchlist_id}")
async def delete_watchlist(watchlist_id: int, db: AsyncSession = Depends(get_db)):
    watchlist = (
        await db.execute(select(Watchlist).where(Watchlist.id == watchlist_id))
    ).scalar_one_or_none()
    if watchlist is None:
        raise HTTPException(status_code=404, detail=f"Watchlist id {watchlist_id} not found.")

    await db.execute(delete(WatchlistItem).where(WatchlistItem.watchlist_id == watchlist_id))
    await db.delete(watchlist)
    await db.commit()
    return {"status": "deleted", "watchlist_id": watchlist_id}


@router.post("/watchlists/{watchlist_id}/items", response_model=WatchlistResponse)
async def add_watchlist_item(watchlist_id: int, payload: WatchlistAddItemRequest, db: AsyncSession = Depends(get_db)):
    watchlist = (
        await db.execute(select(Watchlist).where(Watchlist.id == watchlist_id))
    ).scalar_one_or_none()
    if watchlist is None:
        raise HTTPException(status_code=404, detail=f"Watchlist id {watchlist_id} not found.")

    try:
        record = resolve_to_record(payload.symbol)
    except AssetNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc))

    asset = (
        await db.execute(select(Asset).where(Asset.internal_symbol == record["internal_symbol"]))
    ).scalar_one_or_none()
    if asset is None:
        raise HTTPException(status_code=404, detail=f"Asset '{record['internal_symbol']}' not found.")

    existing = (
        await db.execute(
            select(WatchlistItem)
            .where(WatchlistItem.watchlist_id == watchlist_id, WatchlistItem.asset_id == asset.id)
        )
    ).scalar_one_or_none()
    if existing is not None:
        return await _build_watchlist_response(db, watchlist)

    max_position = (
        await db.execute(
            select(WatchlistItem.position)
            .where(WatchlistItem.watchlist_id == watchlist_id)
            .order_by(WatchlistItem.position.desc())
            .limit(1)
        )
    ).scalar_one_or_none()

    item = WatchlistItem(
        watchlist_id=watchlist_id,
        asset_id=asset.id,
        position=(max_position + 1) if max_position is not None else 0,
    )
    db.add(item)
    await db.commit()
    return await _build_watchlist_response(db, watchlist)


@router.delete("/watchlists/{watchlist_id}/items/{asset_id}", response_model=WatchlistResponse)
async def remove_watchlist_item(watchlist_id: int, asset_id: int, db: AsyncSession = Depends(get_db)):
    watchlist = (
        await db.execute(select(Watchlist).where(Watchlist.id == watchlist_id))
    ).scalar_one_or_none()
    if watchlist is None:
        raise HTTPException(status_code=404, detail=f"Watchlist id {watchlist_id} not found.")

    await db.execute(
        delete(WatchlistItem).where(WatchlistItem.watchlist_id == watchlist_id, WatchlistItem.asset_id == asset_id)
    )
    await db.commit()
    return await _build_watchlist_response(db, watchlist)


@router.patch("/watchlists/{watchlist_id}/items/reorder", response_model=WatchlistResponse)
async def reorder_watchlist_items(watchlist_id: int, payload: WatchlistReorderRequest, db: AsyncSession = Depends(get_db)):
    watchlist = (
        await db.execute(select(Watchlist).where(Watchlist.id == watchlist_id))
    ).scalar_one_or_none()
    if watchlist is None:
        raise HTTPException(status_code=404, detail=f"Watchlist id {watchlist_id} not found.")

    items = (
        await db.execute(select(WatchlistItem).where(WatchlistItem.watchlist_id == watchlist_id))
    ).scalars().all()
    item_by_asset = {item.asset_id: item for item in items}

    for idx, asset_id in enumerate(payload.asset_ids):
        if asset_id not in item_by_asset:
            raise HTTPException(status_code=400, detail=f"Asset id {asset_id} is not in watchlist {watchlist_id}.")
        item_by_asset[asset_id].position = idx

    await db.commit()
    return await _build_watchlist_response(db, watchlist)


@router.get("/watchlists/{watchlist_id}/export")
async def export_watchlist(watchlist_id: int, db: AsyncSession = Depends(get_db)):
    watchlist = (
        await db.execute(select(Watchlist).where(Watchlist.id == watchlist_id))
    ).scalar_one_or_none()
    if watchlist is None:
        raise HTTPException(status_code=404, detail=f"Watchlist id {watchlist_id} not found.")

    response = await _build_watchlist_response(db, watchlist)
    return {
        "watchlist": {
            "name": response.name,
            "is_default": response.is_default,
            "cloud_sync_enabled": response.cloud_sync_enabled,
            "symbols": [item.internal_symbol for item in response.items],
        }
    }


@router.post("/watchlists/{watchlist_id}/import", response_model=WatchlistResponse)
async def import_watchlist(
    watchlist_id: int,
    symbols: list[str],
    db: AsyncSession = Depends(get_db),
):
    watchlist = (
        await db.execute(select(Watchlist).where(Watchlist.id == watchlist_id))
    ).scalar_one_or_none()
    if watchlist is None:
        raise HTTPException(status_code=404, detail=f"Watchlist id {watchlist_id} not found.")

    for symbol in symbols:
        await add_watchlist_item(watchlist_id=watchlist_id, payload=WatchlistAddItemRequest(symbol=symbol), db=db)

    return await _build_watchlist_response(db, watchlist)


@router.get("/positions", response_model=list[PositionResponse])
async def list_positions(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return await _compute_positions(db, current_user.id)


@router.get("/dashboard", response_model=PortfolioDashboardResponse)
async def portfolio_dashboard(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    positions = await _compute_positions(db, current_user.id)
    current_value = sum((p.last_price * abs(p.net_quantity)) for p in positions)
    invested_value = sum((p.average_price * abs(p.net_quantity)) for p in positions)
    total_realized = sum(p.realized_pnl for p in positions)
    total_unrealized = sum(p.unrealized_pnl for p in positions)
    total_pnl = total_realized + total_unrealized
    day_pnl = sum(p.day_pnl for p in positions)

    sector_allocation: dict[str, float] = {}
    asset_allocation: dict[str, float] = {}
    total_abs_value = current_value or 1.0
    for p in positions:
        asset = (await db.execute(select(Asset).where(Asset.internal_symbol == p.symbol))).scalar_one_or_none()
        if asset is None:
            continue
        position_value = p.last_price * abs(p.net_quantity)
        sector = asset.sector or "Unclassified"
        sector_allocation[sector] = sector_allocation.get(sector, 0.0) + position_value
        asset_allocation[p.symbol] = position_value

    sector_allocation = {k: round(v / total_abs_value * 100.0, 2) for k, v in sector_allocation.items()}
    asset_allocation = {k: round(v / total_abs_value * 100.0, 2) for k, v in asset_allocation.items()}

    pct_return = (total_pnl / invested_value * 100.0) if invested_value else 0.0
    return PortfolioDashboardResponse(
        holdings=len([p for p in positions if p.net_quantity != 0]),
        current_value=round(current_value, 6),
        invested_value=round(invested_value, 6),
        total_pnl=round(total_pnl, 6),
        day_pnl=round(day_pnl, 6),
        percentage_return=round(pct_return, 4),
        sector_allocation=sector_allocation,
        asset_allocation=asset_allocation,
    )


@router.post("/positions/{symbol}/exit")
async def exit_position(
    symbol: str,
    payload: PositionActionRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    positions = await _compute_positions(db, current_user.id)
    position = next((p for p in positions if p.symbol == symbol), None)
    if position is None or position.net_quantity == 0:
        raise HTTPException(status_code=404, detail=f"No open position found for {symbol}.")

    asset = (await db.execute(select(Asset).where(Asset.internal_symbol == symbol))).scalar_one_or_none()
    if asset is None:
        raise HTTPException(status_code=404, detail=f"Asset {symbol} not found.")

    close_qty = abs(position.net_quantity)
    close_side = "SELL" if position.net_quantity > 0 else "BUY"
    order = await _create_executed_order(
        db=db,
        user_id=current_user.id,
        asset=asset,
        side=close_side,
        quantity=close_qty,
        market_price=payload.market_price,
        product_type=payload.product_type,
    )
    _audit_position_action(
        db,
        current_user.id,
        "position_exit",
        symbol,
        {"order_id": order.id, "quantity": close_qty, "side": close_side, "execution_mode": "simulated"},
    )
    await db.commit()
    return {"status": "exited", "order_id": order.id, "symbol": symbol, "quantity": close_qty}


@router.post("/positions/{symbol}/reverse")
async def reverse_position(
    symbol: str,
    payload: PositionActionRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    positions = await _compute_positions(db, current_user.id)
    position = next((p for p in positions if p.symbol == symbol), None)
    if position is None or position.net_quantity == 0:
        raise HTTPException(status_code=404, detail=f"No open position found for {symbol}.")

    asset = (await db.execute(select(Asset).where(Asset.internal_symbol == symbol))).scalar_one_or_none()
    if asset is None:
        raise HTTPException(status_code=404, detail=f"Asset {symbol} not found.")

    reverse_qty = abs(position.net_quantity) * 2
    reverse_side = "SELL" if position.net_quantity > 0 else "BUY"
    order = await _create_executed_order(
        db=db,
        user_id=current_user.id,
        asset=asset,
        side=reverse_side,
        quantity=reverse_qty,
        market_price=payload.market_price,
        product_type=payload.product_type,
    )
    _audit_position_action(
        db,
        current_user.id,
        "position_reverse",
        symbol,
        {"order_id": order.id, "quantity": reverse_qty, "side": reverse_side, "execution_mode": "simulated"},
    )
    await db.commit()
    return {"status": "reversed", "order_id": order.id, "symbol": symbol, "quantity": reverse_qty}


@router.post("/positions/{symbol}/add")
async def add_position_quantity(
    symbol: str,
    payload: PositionActionRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    if payload.quantity is None:
        raise HTTPException(status_code=400, detail="quantity is required.")
    positions = await _compute_positions(db, current_user.id)
    position = next((p for p in positions if p.symbol == symbol), None)
    if position is None or position.net_quantity == 0:
        raise HTTPException(status_code=404, detail=f"No open position found for {symbol}.")

    asset = (await db.execute(select(Asset).where(Asset.internal_symbol == symbol))).scalar_one_or_none()
    if asset is None:
        raise HTTPException(status_code=404, detail=f"Asset {symbol} not found.")

    side = "BUY" if position.net_quantity > 0 else "SELL"
    order = await _create_executed_order(
        db=db,
        user_id=current_user.id,
        asset=asset,
        side=side,
        quantity=payload.quantity,
        market_price=payload.market_price,
        product_type=payload.product_type,
    )
    _audit_position_action(
        db,
        current_user.id,
        "position_add",
        symbol,
        {"order_id": order.id, "quantity": payload.quantity, "side": side, "execution_mode": "simulated"},
    )
    await db.commit()
    return {"status": "added", "order_id": order.id, "symbol": symbol, "quantity": payload.quantity}


@router.post("/positions/{symbol}/reduce")
async def reduce_position_quantity(
    symbol: str,
    payload: PositionActionRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    if payload.quantity is None:
        raise HTTPException(status_code=400, detail="quantity is required.")
    positions = await _compute_positions(db, current_user.id)
    position = next((p for p in positions if p.symbol == symbol), None)
    if position is None or position.net_quantity == 0:
        raise HTTPException(status_code=404, detail=f"No open position found for {symbol}.")
    if payload.quantity > abs(position.net_quantity):
        raise HTTPException(status_code=400, detail="Reduce quantity exceeds open position quantity.")

    asset = (await db.execute(select(Asset).where(Asset.internal_symbol == symbol))).scalar_one_or_none()
    if asset is None:
        raise HTTPException(status_code=404, detail=f"Asset {symbol} not found.")

    side = "SELL" if position.net_quantity > 0 else "BUY"
    order = await _create_executed_order(
        db=db,
        user_id=current_user.id,
        asset=asset,
        side=side,
        quantity=payload.quantity,
        market_price=payload.market_price,
        product_type=payload.product_type,
    )
    _audit_position_action(
        db,
        current_user.id,
        "position_reduce",
        symbol,
        {"order_id": order.id, "quantity": payload.quantity, "side": side, "execution_mode": "simulated"},
    )
    await db.commit()
    return {"status": "reduced", "order_id": order.id, "symbol": symbol, "quantity": payload.quantity}


@router.post("/positions/{symbol}/stop-loss")
async def add_position_stop_loss(
    symbol: str,
    payload: PositionActionRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    positions = await _compute_positions(db, current_user.id)
    position = next((p for p in positions if p.symbol == symbol), None)
    if position is None or position.net_quantity == 0:
        raise HTTPException(status_code=404, detail=f"No open position found for {symbol}.")
    asset = (await db.execute(select(Asset).where(Asset.internal_symbol == symbol))).scalar_one_or_none()
    if asset is None:
        raise HTTPException(status_code=404, detail=f"Asset {symbol} not found.")

    side = "SELL" if position.net_quantity > 0 else "BUY"
    protective = OrderTicket(
        user_id=current_user.id,
        asset_id=asset.id,
        side=side,
        quantity=abs(position.net_quantity),
        order_type="stop_loss_market",
        product_type=payload.product_type,
        validity="DAY",
        trigger_price=payload.market_price,
        status="PENDING",
        filled_quantity=0,
        remaining_quantity=abs(position.net_quantity),
        created_at=datetime.now(),
        updated_at=datetime.now(),
    )
    db.add(protective)
    _audit_position_action(
        db,
        current_user.id,
        "position_stop_loss_add",
        symbol,
        {"quantity": abs(position.net_quantity), "side": side, "trigger_price": payload.market_price},
    )
    await db.commit()
    await db.refresh(protective)
    return {"status": "stop_loss_added", "order_id": protective.id, "symbol": symbol}


@router.post("/positions/{symbol}/target")
async def add_position_target(
    symbol: str,
    payload: PositionActionRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    positions = await _compute_positions(db, current_user.id)
    position = next((p for p in positions if p.symbol == symbol), None)
    if position is None or position.net_quantity == 0:
        raise HTTPException(status_code=404, detail=f"No open position found for {symbol}.")
    asset = (await db.execute(select(Asset).where(Asset.internal_symbol == symbol))).scalar_one_or_none()
    if asset is None:
        raise HTTPException(status_code=404, detail=f"Asset {symbol} not found.")

    side = "SELL" if position.net_quantity > 0 else "BUY"
    target = OrderTicket(
        user_id=current_user.id,
        asset_id=asset.id,
        side=side,
        quantity=abs(position.net_quantity),
        order_type="limit",
        product_type=payload.product_type,
        validity="DAY",
        price=payload.market_price,
        status="PENDING",
        filled_quantity=0,
        remaining_quantity=abs(position.net_quantity),
        created_at=datetime.now(),
        updated_at=datetime.now(),
    )
    db.add(target)
    _audit_position_action(
        db,
        current_user.id,
        "position_target_add",
        symbol,
        {"quantity": abs(position.net_quantity), "side": side, "price": payload.market_price},
    )
    await db.commit()
    await db.refresh(target)
    return {"status": "target_added", "order_id": target.id, "symbol": symbol}


@router.post("/positions/{symbol}/convert-product")
async def convert_position_product_type(
    symbol: str,
    payload: PositionActionRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    positions = await _compute_positions(db, current_user.id)
    position = next((p for p in positions if p.symbol == symbol), None)
    if position is None or position.net_quantity == 0:
        raise HTTPException(status_code=404, detail=f"No open position found for {symbol}.")

    asset = (await db.execute(select(Asset).where(Asset.internal_symbol == symbol))).scalar_one_or_none()
    if asset is None:
        raise HTTPException(status_code=404, detail=f"Asset {symbol} not found.")

    latest = (
        await db.execute(
            select(OrderTicket)
            .where(OrderTicket.user_id == current_user.id, OrderTicket.asset_id == asset.id, OrderTicket.status == "EXECUTED")
            .order_by(desc(OrderTicket.executed_at))
            .limit(1)
        )
    ).scalar_one_or_none()
    if latest is None:
        raise HTTPException(status_code=404, detail="No executed position order found.")

    latest.product_type = payload.product_type
    latest.updated_at = datetime.now()
    _audit_position_action(
        db,
        current_user.id,
        "position_product_convert",
        symbol,
        {"order_id": latest.id, "product_type": payload.product_type},
    )
    await db.commit()
    return {"status": "converted", "symbol": symbol, "product_type": payload.product_type}


# ---------------------------------------------------------------------------
# Portfolio analytics
# ---------------------------------------------------------------------------

class AnalyticsResponse(BaseModel):
    trade_count: int
    win_count: int
    loss_count: int
    win_rate: float
    avg_win_pnl: float
    avg_loss_pnl: float
    profit_factor: float
    total_pnl: float
    max_drawdown: float
    sharpe_ratio: float | None
    sortino_ratio: float | None
    days_covered: int
    period_days: int


@router.get("/analytics", response_model=AnalyticsResponse)
async def portfolio_analytics(
    days: int = Query(30, ge=1, le=365, description="Look-back window in calendar days"),
    bot_id: Optional[int] = Query(None, description="Filter to a specific bot (omit for all)"),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Compute portfolio analytics (Sharpe, Sortino, max-drawdown, win-rate, profit
    factor) over the specified look-back window from closed paper trades.
    """
    since = datetime.now(timezone.utc) - timedelta(days=days)

    q = select(PaperTrade).where(
        PaperTrade.status == "CLOSED",
        PaperTrade.closed_at >= since,
    )
    if bot_id is not None:
        q = q.where(PaperTrade.bot_id == bot_id)
    q = q.order_by(PaperTrade.closed_at)

    rows = (await db.execute(q)).scalars().all()
    pnl_values = [float(t.points_pnl) for t in rows]

    result = compute_analytics(pnl_values)
    result.days_covered = days

    return AnalyticsResponse(
        trade_count=result.trade_count,
        win_count=result.win_count,
        loss_count=result.loss_count,
        win_rate=round(result.win_rate, 4),
        avg_win_pnl=round(result.avg_win_pnl, 4),
        avg_loss_pnl=round(result.avg_loss_pnl, 4),
        profit_factor=round(result.profit_factor, 4),
        total_pnl=round(result.total_pnl, 4),
        max_drawdown=round(result.max_drawdown, 4),
        sharpe_ratio=result.sharpe_ratio,
        sortino_ratio=result.sortino_ratio,
        days_covered=days,
        period_days=days,
    )
