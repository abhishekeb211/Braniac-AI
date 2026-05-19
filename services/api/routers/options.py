"""Options chain and derivatives analytics router."""

from __future__ import annotations

from datetime import date, datetime, timezone
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from market_ai.data.assets.asset_resolver import AssetNotFoundError, resolve_to_record
from market_ai.db.models import AdvancedOrderLeg, AdvancedOrderWorkflow, Asset, OptionChainSnapshot, OptionStrategy, OptionStrategyLeg, User
from market_ai.db.session import get_db
from market_ai.derivatives.options_chain import OptionQuote, classify_moneyness, oi_buildup_label, summarize_chain
from market_ai.derivatives.strategy_builder import StrategyLeg, scenario_prices, strategy_payoff, template_legs
from market_ai.security.auth import get_current_user

router = APIRouter()


class OptionSnapshotIngestRequest(BaseModel):
    underlying_symbol: str
    expiry: date
    strike_price: float = Field(..., gt=0)
    option_type: str = Field(..., pattern="^(call|put)$")
    last_price: float | None = Field(default=None, ge=0)
    bid: float | None = Field(default=None, ge=0)
    ask: float | None = Field(default=None, ge=0)
    volume: float | None = Field(default=None, ge=0)
    open_interest: float | None = Field(default=None, ge=0)
    change_in_oi: float | None = None
    implied_volatility: float | None = Field(default=None, ge=0)
    delta: float | None = None
    gamma: float | None = None
    theta: float | None = None
    vega: float | None = None
    rho: float | None = None
    underlying_price: float | None = Field(default=None, gt=0)
    data_source: str = "internal"
    snapshot_at: datetime | None = None


class OptionQuoteResponse(BaseModel):
    id: int
    expiry: date
    strike_price: float
    option_type: str
    last_price: float | None
    bid: float | None
    ask: float | None
    spread: float | None
    volume: float | None
    open_interest: float | None
    change_in_oi: float | None
    implied_volatility: float | None
    delta: float | None
    gamma: float | None
    theta: float | None
    vega: float | None
    rho: float | None
    moneyness: str
    liquidity_warning: bool
    oi_buildup: str
    snapshot_at: datetime


class OptionChainResponse(BaseModel):
    underlying_symbol: str
    underlying_price: float
    summary: dict
    quotes: list[OptionQuoteResponse]


class StrategyLegRequest(BaseModel):
    option_type: str = Field(..., pattern="^(call|put)$")
    side: str = Field(..., pattern="^(BUY|SELL)$")
    strike_price: float = Field(..., gt=0)
    expiry: date
    quantity: int = Field(..., gt=0)
    premium: float = Field(..., ge=0)
    delta: float | None = None
    gamma: float | None = None
    theta: float | None = None
    vega: float | None = None
    rho: float | None = None


class StrategyCreateRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=128)
    underlying_symbol: str
    legs: list[StrategyLegRequest]
    template_name: str | None = None
    underlying_price: float = Field(..., gt=0)


class StrategyTemplateRequest(BaseModel):
    name: str
    underlying_symbol: str
    template_name: str
    expiry: date
    underlying_price: float = Field(..., gt=0)
    quantity: int = Field(1, gt=0)


class StrategyScenarioRequest(BaseModel):
    underlying_price: float = Field(..., gt=0)
    width_pct: float = Field(0.2, gt=0, le=1)
    steps: int = Field(9, ge=2, le=51)


class StrategyResponse(BaseModel):
    id: int
    name: str
    underlying_symbol: str
    template_name: str | None
    status: str
    legs: list[StrategyLegRequest]
    analysis: dict


async def _load_underlying(db: AsyncSession, symbol: str) -> Asset:
    try:
        record = resolve_to_record(symbol)
    except AssetNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    asset = (
        await db.execute(select(Asset).where(Asset.internal_symbol == record["internal_symbol"]))
    ).scalar_one_or_none()
    if asset is None:
        raise HTTPException(status_code=404, detail=f"Underlying asset {record['internal_symbol']} not found.")
    return asset


def _decimal_or_none(value: float | None) -> Decimal | None:
    return Decimal(str(value)) if value is not None else None


def _to_quote(snapshot: OptionChainSnapshot) -> OptionQuote:
    return OptionQuote(
        strike_price=Decimal(str(snapshot.strike_price)),
        option_type=snapshot.option_type,
        last_price=_decimal_or_none(float(snapshot.last_price)) if snapshot.last_price is not None else None,
        bid=_decimal_or_none(float(snapshot.bid)) if snapshot.bid is not None else None,
        ask=_decimal_or_none(float(snapshot.ask)) if snapshot.ask is not None else None,
        volume=_decimal_or_none(float(snapshot.volume)) if snapshot.volume is not None else None,
        open_interest=_decimal_or_none(float(snapshot.open_interest)) if snapshot.open_interest is not None else None,
        change_in_oi=_decimal_or_none(float(snapshot.change_in_oi)) if snapshot.change_in_oi is not None else None,
        implied_volatility=snapshot.implied_volatility,
        delta=snapshot.delta,
        gamma=snapshot.gamma,
        theta=snapshot.theta,
        vega=snapshot.vega,
        rho=snapshot.rho,
        expiry=snapshot.expiry,
    )


def _strategy_leg_from_request(leg: StrategyLegRequest) -> StrategyLeg:
    return StrategyLeg(
        option_type=leg.option_type,
        side=leg.side,
        strike_price=Decimal(str(leg.strike_price)),
        expiry=leg.expiry,
        quantity=leg.quantity,
        premium=Decimal(str(leg.premium)),
        delta=leg.delta,
        gamma=leg.gamma,
        theta=leg.theta,
        vega=leg.vega,
        rho=leg.rho,
    )


def _strategy_leg_response(leg: OptionStrategyLeg) -> StrategyLegRequest:
    return StrategyLegRequest(
        option_type=leg.option_type,
        side=leg.side,
        strike_price=float(leg.strike_price),
        expiry=leg.expiry,
        quantity=leg.quantity,
        premium=float(leg.premium),
        delta=leg.delta,
        gamma=leg.gamma,
        theta=leg.theta,
        vega=leg.vega,
        rho=leg.rho,
    )


async def _serialize_strategy(db: AsyncSession, strategy: OptionStrategy, underlying_price: float) -> StrategyResponse:
    legs = (
        await db.execute(
            select(OptionStrategyLeg)
            .where(OptionStrategyLeg.strategy_id == strategy.id)
            .order_by(OptionStrategyLeg.leg_index.asc())
        )
    ).scalars().all()
    request_legs = [_strategy_leg_response(leg) for leg in legs]
    calc_legs = [_strategy_leg_from_request(leg) for leg in request_legs]
    analysis = strategy_payoff(
        calc_legs,
        scenario_prices(Decimal(str(underlying_price))),
    )
    return StrategyResponse(
        id=strategy.id,
        name=strategy.name,
        underlying_symbol=strategy.underlying_symbol,
        template_name=strategy.template_name,
        status=strategy.status,
        legs=request_legs,
        analysis=analysis,
    )


@router.post("/snapshots", status_code=201)
async def ingest_option_snapshot(payload: OptionSnapshotIngestRequest, db: AsyncSession = Depends(get_db)):
    underlying = await _load_underlying(db, payload.underlying_symbol)
    snapshot = OptionChainSnapshot(
        underlying_asset_id=underlying.id,
        underlying_symbol=underlying.internal_symbol,
        expiry=payload.expiry,
        strike_price=Decimal(str(payload.strike_price)),
        option_type=payload.option_type,
        last_price=_decimal_or_none(payload.last_price),
        bid=_decimal_or_none(payload.bid),
        ask=_decimal_or_none(payload.ask),
        volume=_decimal_or_none(payload.volume),
        open_interest=_decimal_or_none(payload.open_interest),
        change_in_oi=_decimal_or_none(payload.change_in_oi),
        implied_volatility=payload.implied_volatility,
        delta=payload.delta,
        gamma=payload.gamma,
        theta=payload.theta,
        vega=payload.vega,
        rho=payload.rho,
        underlying_price=_decimal_or_none(payload.underlying_price),
        data_source=payload.data_source,
        snapshot_at=payload.snapshot_at or datetime.now(timezone.utc),
    )
    db.add(snapshot)
    await db.commit()
    await db.refresh(snapshot)
    return {"status": "created", "snapshot_id": snapshot.id}


@router.get("/chain/{underlying_symbol}", response_model=OptionChainResponse)
async def get_option_chain(
    underlying_symbol: str,
    expiry: date | None = None,
    db: AsyncSession = Depends(get_db),
):
    underlying = await _load_underlying(db, underlying_symbol)
    stmt = select(OptionChainSnapshot).where(OptionChainSnapshot.underlying_asset_id == underlying.id)
    if expiry is not None:
        stmt = stmt.where(OptionChainSnapshot.expiry == expiry)
    snapshots = (await db.execute(stmt.order_by(OptionChainSnapshot.expiry.asc(), OptionChainSnapshot.strike_price.asc()))).scalars().all()
    if not snapshots:
        return OptionChainResponse(underlying_symbol=underlying.internal_symbol, underlying_price=0.0, summary=summarize_chain([], Decimal("0")), quotes=[])

    underlying_price = next((Decimal(str(s.underlying_price)) for s in snapshots if s.underlying_price is not None), Decimal("0"))
    quotes = [_to_quote(snapshot) for snapshot in snapshots]
    responses: list[OptionQuoteResponse] = []
    for snapshot, quote in zip(snapshots, quotes):
        bid = float(snapshot.bid) if snapshot.bid is not None else None
        ask = float(snapshot.ask) if snapshot.ask is not None else None
        spread = round(ask - bid, 6) if bid is not None and ask is not None else None
        liquidity_warning = bool((snapshot.volume is None or float(snapshot.volume) <= 0) or spread is None or spread > max(float(snapshot.last_price or 0) * 0.1, 0.05))
        responses.append(
            OptionQuoteResponse(
                id=snapshot.id,
                expiry=snapshot.expiry,
                strike_price=float(snapshot.strike_price),
                option_type=snapshot.option_type,
                last_price=float(snapshot.last_price) if snapshot.last_price is not None else None,
                bid=bid,
                ask=ask,
                spread=spread,
                volume=float(snapshot.volume) if snapshot.volume is not None else None,
                open_interest=float(snapshot.open_interest) if snapshot.open_interest is not None else None,
                change_in_oi=float(snapshot.change_in_oi) if snapshot.change_in_oi is not None else None,
                implied_volatility=snapshot.implied_volatility,
                delta=snapshot.delta,
                gamma=snapshot.gamma,
                theta=snapshot.theta,
                vega=snapshot.vega,
                rho=snapshot.rho,
                moneyness=classify_moneyness(quote, underlying_price),
                liquidity_warning=liquidity_warning,
                oi_buildup=oi_buildup_label(quote),
                snapshot_at=snapshot.snapshot_at,
            )
        )

    return OptionChainResponse(
        underlying_symbol=underlying.internal_symbol,
        underlying_price=float(underlying_price),
        summary=summarize_chain(quotes, underlying_price),
        quotes=responses,
    )


@router.get("/expiries/{underlying_symbol}")
async def list_expiries(underlying_symbol: str, db: AsyncSession = Depends(get_db)):
    underlying = await _load_underlying(db, underlying_symbol)
    rows = (
        await db.execute(
            select(OptionChainSnapshot.expiry)
            .where(OptionChainSnapshot.underlying_asset_id == underlying.id)
            .distinct()
            .order_by(OptionChainSnapshot.expiry.asc())
        )
    ).scalars().all()
    return {"underlying_symbol": underlying.internal_symbol, "expiries": rows}


@router.get("/analytics/{underlying_symbol}")
async def option_analytics(
    underlying_symbol: str,
    expiry: date | None = Query(default=None),
    db: AsyncSession = Depends(get_db),
):
    chain = await get_option_chain(underlying_symbol=underlying_symbol, expiry=expiry, db=db)
    iv_by_strike = {
        str(q.strike_price): q.implied_volatility
        for q in chain.quotes
        if q.implied_volatility is not None
    }
    oi_by_strike: dict[str, dict[str, float]] = {}
    for q in chain.quotes:
        bucket = oi_by_strike.setdefault(str(q.strike_price), {"call": 0.0, "put": 0.0})
        bucket[q.option_type] += q.open_interest or 0.0
    return {
        "underlying_symbol": chain.underlying_symbol,
        "summary": chain.summary,
        "iv_by_strike": iv_by_strike,
        "oi_by_strike": oi_by_strike,
    }


@router.post("/strategies", response_model=StrategyResponse, status_code=201)
async def create_strategy(
    payload: StrategyCreateRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    if not payload.legs:
        raise HTTPException(status_code=400, detail="Strategy must include at least one leg.")
    underlying = await _load_underlying(db, payload.underlying_symbol)
    strategy = OptionStrategy(
        user_id=current_user.id,
        name=payload.name,
        underlying_symbol=underlying.internal_symbol,
        template_name=payload.template_name,
        status="saved",
        scenario={"underlying_price": payload.underlying_price},
    )
    db.add(strategy)
    await db.flush()
    for idx, leg in enumerate(payload.legs):
        db.add(
            OptionStrategyLeg(
                strategy_id=strategy.id,
                option_type=leg.option_type,
                side=leg.side,
                strike_price=Decimal(str(leg.strike_price)),
                expiry=leg.expiry,
                quantity=leg.quantity,
                premium=Decimal(str(leg.premium)),
                delta=leg.delta,
                gamma=leg.gamma,
                theta=leg.theta,
                vega=leg.vega,
                rho=leg.rho,
                leg_index=idx,
            )
        )
    await db.commit()
    await db.refresh(strategy)
    return await _serialize_strategy(db, strategy, payload.underlying_price)


@router.post("/strategies/templates", response_model=StrategyResponse, status_code=201)
async def create_strategy_from_template(
    payload: StrategyTemplateRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    try:
        legs = template_legs(
            payload.template_name,
            Decimal(str(payload.underlying_price)),
            payload.expiry,
            payload.quantity,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return await create_strategy(
        StrategyCreateRequest(
            name=payload.name,
            underlying_symbol=payload.underlying_symbol,
            template_name=payload.template_name,
            underlying_price=payload.underlying_price,
            legs=[
                StrategyLegRequest(
                    option_type=leg.option_type,
                    side=leg.side,
                    strike_price=float(leg.strike_price),
                    expiry=leg.expiry,
                    quantity=leg.quantity,
                    premium=float(leg.premium),
                )
                for leg in legs
            ],
        ),
        current_user=current_user,
        db=db,
    )


@router.get("/strategies/{strategy_id}", response_model=StrategyResponse)
async def get_strategy(
    strategy_id: int,
    underlying_price: float = Query(..., gt=0),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    strategy = (
        await db.execute(
            select(OptionStrategy).where(OptionStrategy.id == strategy_id, OptionStrategy.user_id == current_user.id)
        )
    ).scalar_one_or_none()
    if strategy is None:
        raise HTTPException(status_code=404, detail=f"Strategy {strategy_id} not found.")
    return await _serialize_strategy(db, strategy, underlying_price)


@router.post("/strategies/{strategy_id}/scenario")
async def analyze_strategy_scenario(
    strategy_id: int,
    payload: StrategyScenarioRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    strategy = (
        await db.execute(
            select(OptionStrategy).where(OptionStrategy.id == strategy_id, OptionStrategy.user_id == current_user.id)
        )
    ).scalar_one_or_none()
    if strategy is None:
        raise HTTPException(status_code=404, detail=f"Strategy {strategy_id} not found.")
    legs = (
        await db.execute(
            select(OptionStrategyLeg)
            .where(OptionStrategyLeg.strategy_id == strategy.id)
            .order_by(OptionStrategyLeg.leg_index.asc())
        )
    ).scalars().all()
    calc_legs = [_strategy_leg_from_request(_strategy_leg_response(leg)) for leg in legs]
    analysis = strategy_payoff(
        calc_legs,
        scenario_prices(Decimal(str(payload.underlying_price)), Decimal(str(payload.width_pct)), payload.steps),
    )
    strategy.scenario = payload.model_dump()
    await db.commit()
    return {"strategy_id": strategy.id, "analysis": analysis}


@router.post("/strategies/{strategy_id}/clone", response_model=StrategyResponse, status_code=201)
async def clone_strategy(
    strategy_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    source = (
        await db.execute(
            select(OptionStrategy).where(OptionStrategy.id == strategy_id, OptionStrategy.user_id == current_user.id)
        )
    ).scalar_one_or_none()
    if source is None:
        raise HTTPException(status_code=404, detail=f"Strategy {strategy_id} not found.")
    legs = (
        await db.execute(
            select(OptionStrategyLeg)
            .where(OptionStrategyLeg.strategy_id == source.id)
            .order_by(OptionStrategyLeg.leg_index.asc())
        )
    ).scalars().all()
    request = StrategyCreateRequest(
        name=f"{source.name} Copy",
        underlying_symbol=source.underlying_symbol,
        template_name=source.template_name,
        underlying_price=float((source.scenario or {}).get("underlying_price", 1.0)),
        legs=[_strategy_leg_response(leg) for leg in legs],
    )
    return await create_strategy(request, current_user=current_user, db=db)


@router.post("/strategies/{strategy_id}/convert-to-basket")
async def convert_strategy_to_basket(
    strategy_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    strategy = (
        await db.execute(
            select(OptionStrategy).where(OptionStrategy.id == strategy_id, OptionStrategy.user_id == current_user.id)
        )
    ).scalar_one_or_none()
    if strategy is None:
        raise HTTPException(status_code=404, detail=f"Strategy {strategy_id} not found.")
    workflow = AdvancedOrderWorkflow(
        user_id=current_user.id,
        workflow_key=f"strategy-basket-{strategy.id}",
        workflow_type="basket",
        status="PENDING",
        payload={"source_strategy_id": strategy.id, "name": strategy.name},
    )
    db.add(workflow)
    await db.flush()
    legs = (
        await db.execute(
            select(OptionStrategyLeg)
            .where(OptionStrategyLeg.strategy_id == strategy.id)
            .order_by(OptionStrategyLeg.leg_index.asc())
        )
    ).scalars().all()
    for idx, leg in enumerate(legs):
        db.add(
            AdvancedOrderLeg(
                workflow_id=workflow.id,
                order_id=None,
                leg_label="OPTION",
                leg_index=idx,
                status="PENDING",
                payload={
                    "option_type": leg.option_type,
                    "side": leg.side,
                    "strike_price": float(leg.strike_price),
                    "expiry": leg.expiry.isoformat(),
                    "quantity": leg.quantity,
                    "premium": float(leg.premium),
                },
            )
        )
    await db.commit()
    return {"workflow_key": workflow.workflow_key, "source_strategy_id": strategy.id, "legs": len(legs)}
