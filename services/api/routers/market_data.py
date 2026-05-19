"""Market data router for live quote snapshots."""

from __future__ import annotations

import asyncio
from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, WebSocket, WebSocketDisconnect
from pydantic import BaseModel, Field
from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from market_ai.data.assets.asset_resolver import AssetNotFoundError, resolve_to_record
from market_ai.data.compliance import enforce_data_compliance
from market_ai.db.models import Asset, OhlcvBar
from market_ai.db.session import get_db


router = APIRouter()


class LiveQuoteResponse(BaseModel):
    symbol: str
    interval: str
    as_of: datetime
    last_traded_price: float
    open: float
    high: float
    low: float
    close: float
    previous_close: float
    volume: float
    percentage_change: float
    bid_price: Optional[float] = None
    ask_price: Optional[float] = None
    bid_quantity: Optional[float] = None
    ask_quantity: Optional[float] = None
    open_interest: Optional[float] = None
    change_in_open_interest: Optional[float] = None


def _to_float(value, default: float = 0.0) -> float:
    if value is None:
        return default
    return float(value)


def _estimate_l1(last_price: float, volume: float) -> tuple[float, float, float, float]:
    # Conservative synthetic L1 estimate when provider L1 depth is unavailable.
    spread = max(last_price * 0.0002, 0.01)
    bid = last_price - spread / 2
    ask = last_price + spread / 2
    depth = max(volume * 0.01, 1.0)
    return bid, ask, depth, depth


async def _load_quote(symbol: str, interval: str, db: AsyncSession) -> LiveQuoteResponse:
    try:
        record = resolve_to_record(symbol)
    except AssetNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc))

    asset = (
        await db.execute(select(Asset).where(Asset.internal_symbol == record["internal_symbol"]))
    ).scalar_one_or_none()
    if asset is None:
        raise HTTPException(status_code=404, detail=f"Asset '{record['internal_symbol']}' not found.")

    enforce_data_compliance(interval=interval, endpoint_type="api")

    bars = (
        await db.execute(
            select(OhlcvBar)
            .where(OhlcvBar.asset_id == asset.id, OhlcvBar.interval == interval)
            .order_by(desc(OhlcvBar.time))
            .limit(2)
        )
    ).scalars().all()

    if not bars:
        raise HTTPException(status_code=404, detail=f"No {interval} bars available for {record['internal_symbol']}.")

    latest = bars[0]
    previous_close = _to_float(bars[1].close, default=_to_float(latest.close)) if len(bars) > 1 else _to_float(latest.close)

    close_price = _to_float(latest.close)
    pct_change = ((close_price - previous_close) / previous_close * 100.0) if previous_close else 0.0
    volume = _to_float(latest.volume)
    bid, ask, bid_qty, ask_qty = _estimate_l1(close_price, volume)

    return LiveQuoteResponse(
        symbol=record["internal_symbol"],
        interval=interval,
        as_of=latest.time if latest.time else datetime.now(timezone.utc),
        last_traded_price=close_price,
        open=_to_float(latest.open),
        high=_to_float(latest.high),
        low=_to_float(latest.low),
        close=close_price,
        previous_close=previous_close,
        volume=volume,
        percentage_change=pct_change,
        bid_price=bid,
        ask_price=ask,
        bid_quantity=bid_qty,
        ask_quantity=ask_qty,
        open_interest=0.0,
        change_in_open_interest=0.0,
    )


@router.get("/quote/{symbol}", response_model=LiveQuoteResponse)
async def get_live_quote(
    symbol: str,
    interval: str = Query("1d", pattern="^(1m|3m|5m|15m|1h|1d|1w|1M)$"),
    db: AsyncSession = Depends(get_db),
):
    return await _load_quote(symbol=symbol, interval=interval, db=db)


@router.websocket("/stream/{symbol}")
async def stream_live_quote(websocket: WebSocket, symbol: str, interval: str = "1d"):
    await websocket.accept()
    interval = interval if interval in {"1m", "3m", "5m", "15m", "1h", "1d", "1w", "1M"} else "1d"
    try:
        while True:
            async for db in get_db():
                quote = await _load_quote(symbol=symbol, interval=interval, db=db)
                await websocket.send_json(quote.model_dump(mode="json"))
                break
            await asyncio.sleep(1.0)
    except (WebSocketDisconnect, HTTPException):
        await websocket.close()
