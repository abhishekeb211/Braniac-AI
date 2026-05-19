"""Position ledger calculations derived from executed order fills."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from market_ai.db.models import Asset, OhlcvBar, OrderExecution, OrderTicket


@dataclass(frozen=True)
class Fill:
    symbol: str
    asset_id: int
    side: str
    quantity: int
    price: Decimal
    product_type: str = "delivery"
    trade_day: date | None = None


@dataclass(frozen=True)
class PositionSnapshot:
    symbol: str
    asset_id: int
    quantity: int
    average_price: Decimal
    last_price: Decimal
    unrealized_pnl: Decimal
    realized_pnl: Decimal
    day_pnl: Decimal
    product_type: str
    buy_quantity: int
    sell_quantity: int
    net_quantity: int


ZERO = Decimal("0")


def _q(value: Decimal) -> Decimal:
    return value.quantize(Decimal("0.000001"))


def calculate_position(fills: list[Fill], last_price: Decimal, today: date | None = None) -> PositionSnapshot:
    """Calculate a single-symbol position using average-cost realized P&L."""
    if not fills:
        raise ValueError("fills are required")

    first = fills[0]
    net_qty = 0
    avg_price = ZERO
    realized = ZERO
    day_realized = ZERO
    buy_qty = 0
    sell_qty = 0
    product_type = first.product_type

    for fill in fills:
        qty = int(fill.quantity)
        signed_qty = qty if fill.side == "BUY" else -qty
        price = Decimal(fill.price)
        product_type = fill.product_type or product_type
        is_today = today is not None and fill.trade_day == today

        if fill.side == "BUY":
            buy_qty += qty
        else:
            sell_qty += qty

        if net_qty == 0 or (net_qty > 0 and signed_qty > 0) or (net_qty < 0 and signed_qty < 0):
            total_abs_qty = abs(net_qty) + qty
            avg_price = ((avg_price * abs(net_qty)) + (price * qty)) / Decimal(total_abs_qty)
            net_qty += signed_qty
            continue

        closing_qty = min(abs(net_qty), qty)
        if net_qty > 0:
            fill_realized = (price - avg_price) * Decimal(closing_qty)
        else:
            fill_realized = (avg_price - price) * Decimal(closing_qty)
        realized += fill_realized
        if is_today:
            day_realized += fill_realized

        remaining_qty = qty - closing_qty
        net_qty += signed_qty
        if net_qty == 0:
            avg_price = ZERO
        elif remaining_qty > 0:
            avg_price = price

    if net_qty > 0:
        unrealized = (last_price - avg_price) * Decimal(net_qty)
    elif net_qty < 0:
        unrealized = (avg_price - last_price) * Decimal(abs(net_qty))
    else:
        unrealized = ZERO

    return PositionSnapshot(
        symbol=first.symbol,
        asset_id=first.asset_id,
        quantity=abs(net_qty),
        average_price=_q(avg_price),
        last_price=_q(last_price),
        unrealized_pnl=_q(unrealized),
        realized_pnl=_q(realized),
        day_pnl=_q(day_realized + unrealized),
        product_type=product_type,
        buy_quantity=buy_qty,
        sell_quantity=sell_qty,
        net_quantity=net_qty,
    )


async def latest_price(db: AsyncSession, asset_id: int) -> Decimal:
    bar = (
        await db.execute(
            select(OhlcvBar)
            .where(OhlcvBar.asset_id == asset_id, OhlcvBar.interval == "1d")
            .order_by(desc(OhlcvBar.time))
            .limit(1)
        )
    ).scalar_one_or_none()
    return Decimal(str(bar.close)) if bar and bar.close is not None else ZERO


async def load_position_snapshots(db: AsyncSession, user_id: int, today: date | None = None) -> list[PositionSnapshot]:
    rows = (
        await db.execute(
            select(OrderExecution, OrderTicket, Asset)
            .join(OrderTicket, OrderExecution.order_id == OrderTicket.id)
            .join(Asset, OrderTicket.asset_id == Asset.id)
            .where(OrderTicket.user_id == user_id, OrderTicket.status == "EXECUTED")
            .order_by(OrderExecution.trade_time.asc())
        )
    ).all()

    grouped: dict[int, list[Fill]] = {}
    for execution, order, asset in rows:
        trade_day = execution.trade_time.date() if execution.trade_time is not None else None
        grouped.setdefault(asset.id, []).append(
            Fill(
                symbol=asset.internal_symbol,
                asset_id=asset.id,
                side=execution.side,
                quantity=int(execution.trade_quantity),
                price=Decimal(str(execution.trade_price)),
                product_type=order.product_type,
                trade_day=trade_day,
            )
        )

    snapshots: list[PositionSnapshot] = []
    for asset_id, fills in grouped.items():
        snapshots.append(calculate_position(fills, await latest_price(db, asset_id), today=today))
    return snapshots

