"""
Signals router — Phase 8.

GET  /api/v1/signals/{internal_symbol}          — list signals for a symbol
GET  /api/v1/signals/{internal_symbol}/latest   — latest signal with full evidence
GET  /api/v1/signals/                           — list all recent signals (filtered)
POST /api/v1/signals/generate                   — on-demand signal generation
"""

from __future__ import annotations

import logging
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import select, desc
from sqlalchemy.ext.asyncio import AsyncSession

from market_ai.db.session import get_db
from market_ai.db.models import Asset, Signal
from market_ai.data.quality.live_gate import LiveDataQualityError, assert_live_quality_allowed
from market_ai.signals.contract import normalize_action_class, normalize_direction, normalize_signal

logger = logging.getLogger(__name__)
router = APIRouter()


# ── Response models ───────────────────────────────────────────────────────────

class SignalSummary(BaseModel):
    """Lightweight signal row for list endpoints."""
    id: int
    symbol: str
    timeframe: str
    signal: str
    direction: Optional[str]
    action_class: str
    confidence: Optional[float]
    entry_price: Optional[float]
    stop_loss: Optional[float]
    target_1: Optional[float]
    rrr: Optional[float]
    data_quality_state: Optional[str]
    event_risk_flag: bool
    rejection_reason: Optional[str]
    created_at: str

    model_config = {"from_attributes": True}


class SignalDetail(SignalSummary):
    """Full signal row with complete evidence chain."""
    target_2: Optional[float]
    target_3: Optional[float]
    invalidation_text: Optional[str]
    trigger_reason: Optional[str]
    evidence: Optional[dict]
    score_components: Optional[dict]
    setup_id: Optional[int]
    pattern_event_id: Optional[int]


class GenerateRequest(BaseModel):
    symbol: str = Field(..., description="Internal symbol to generate signal for")
    timeframe: str = Field("1d", description="Chart timeframe")


class GenerateResponse(BaseModel):
    symbol: str
    timeframe: str
    signal: str
    direction: Optional[str]
    action_class: str
    confidence: float
    entry_price: Optional[float]
    stop_loss: Optional[float]
    target_1: Optional[float]
    rrr: Optional[float]
    trigger_reason: Optional[str]
    rejection_reason: Optional[str]
    evidence: Optional[dict]
    score_components: Optional[dict]
    created_at: str


# ── Helpers ───────────────────────────────────────────────────────────────────

def _numeric_to_float(v) -> Optional[float]:
    return float(v) if v is not None else None


def _signal_to_summary(sig: Signal, symbol: str) -> SignalSummary:
    return SignalSummary(
        id=sig.id,
        symbol=symbol,
        timeframe=sig.timeframe or "1d",
        signal=normalize_signal(sig.signal),
        direction=normalize_direction(sig.direction or sig.signal),
        action_class=normalize_action_class(sig.action_class),
        confidence=sig.confidence,
        entry_price=_numeric_to_float(sig.entry_price),
        stop_loss=_numeric_to_float(sig.stop_loss),
        target_1=_numeric_to_float(sig.target_1),
        rrr=sig.rrr,
        data_quality_state=sig.data_quality_state,
        event_risk_flag=bool(sig.event_risk_flag),
        rejection_reason=sig.rejection_reason,
        created_at=sig.created_at.isoformat(),
    )


def _signal_to_detail(sig: Signal, symbol: str) -> SignalDetail:
    summary = _signal_to_summary(sig, symbol)
    return SignalDetail(
        **summary.model_dump(),
        target_2=_numeric_to_float(sig.target_2),
        target_3=_numeric_to_float(sig.target_3),
        invalidation_text=sig.invalidation_text,
        trigger_reason=sig.trigger_reason,
        evidence=sig.evidence,
        score_components=sig.score_components,
        setup_id=sig.setup_id,
        pattern_event_id=sig.pattern_event_id,
    )


# ── Endpoints ─────────────────────────────────────────────────────────────────

@router.get("/", response_model=list[SignalSummary])
async def list_signals(
    action_class: Optional[str] = Query(None, description="Filter by PASS | WARN | REJECT"),
    direction: Optional[str] = Query(None, description="Filter by BUY | SELL | NEUTRAL"),
    limit: int = Query(50, ge=1, le=500),
    db: AsyncSession = Depends(get_db),
):
    """Return recent signals across all assets, newest first."""
    stmt = (
        select(Signal, Asset.internal_symbol)
        .join(Asset, Signal.asset_id == Asset.id)
        .order_by(desc(Signal.created_at))
        .limit(limit)
    )
    if action_class:
        stmt = stmt.where(Signal.action_class == action_class.upper())
    if direction:
        stmt = stmt.where(Signal.direction == direction.upper())

    rows = (await db.execute(stmt)).all()
    return [_signal_to_summary(sig, symbol) for sig, symbol in rows]


@router.get("/{internal_symbol}", response_model=list[SignalSummary])
async def get_signals_for_symbol(
    internal_symbol: str,
    limit: int = Query(20, ge=1, le=200),
    action_class: Optional[str] = Query(None),
    db: AsyncSession = Depends(get_db),
):
    """Return signal history for a symbol, newest first."""
    asset = (
        await db.execute(select(Asset).where(Asset.internal_symbol == internal_symbol))
    ).scalar_one_or_none()
    if not asset:
        raise HTTPException(status_code=404, detail=f"Asset '{internal_symbol}' not found.")

    stmt = (
        select(Signal)
        .where(Signal.asset_id == asset.id)
        .order_by(desc(Signal.created_at))
        .limit(limit)
    )
    if action_class:
        stmt = stmt.where(Signal.action_class == action_class.upper())

    signals = (await db.execute(stmt)).scalars().all()
    return [_signal_to_summary(sig, internal_symbol) for sig in signals]


@router.get("/{internal_symbol}/latest", response_model=Optional[SignalDetail])
async def get_latest_signal(
    internal_symbol: str,
    db: AsyncSession = Depends(get_db),
):
    """Return the most recent signal with complete evidence chain."""
    asset = (
        await db.execute(select(Asset).where(Asset.internal_symbol == internal_symbol))
    ).scalar_one_or_none()
    if not asset:
        raise HTTPException(status_code=404, detail=f"Asset '{internal_symbol}' not found.")

    sig = (
        await db.execute(
            select(Signal)
            .where(Signal.asset_id == asset.id)
            .order_by(desc(Signal.created_at))
            .limit(1)
        )
    ).scalar_one_or_none()

    if not sig:
        return None

    return _signal_to_detail(sig, internal_symbol)


@router.post("/generate", response_model=GenerateResponse)
async def generate_signal(
    payload: GenerateRequest,
    db: AsyncSession = Depends(get_db),
):
    """
    On-demand signal generation for a single symbol.
    Runs the full Phase 8 pipeline: score → reject → evidence → persist.
    """
    from market_ai.data.assets.asset_resolver import resolve_to_record, AssetNotFoundError

    try:
        record = resolve_to_record(payload.symbol)
    except AssetNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc))

    internal = record["internal_symbol"]

    asset = (
        await db.execute(select(Asset).where(Asset.internal_symbol == internal))
    ).scalar_one_or_none()
    if not asset:
        raise HTTPException(status_code=404, detail=f"Asset '{internal}' not in database.")

    try:
        await assert_live_quality_allowed(db, asset.id)
    except LiveDataQualityError as exc:
        raise HTTPException(status_code=409, detail=exc.detail)

    from market_ai.signals.signal_builder import SignalBuilder

    builder = SignalBuilder(db, timeframe=payload.timeframe)
    result = await builder.build(asset.id, internal)

    return GenerateResponse(
        symbol=result["symbol"],
        timeframe=result["timeframe"],
        signal=result["signal"],
        direction=result.get("direction"),
        action_class=result["action_class"],
        confidence=result["confidence"],
        entry_price=result.get("entry_price"),
        stop_loss=result.get("stop_loss"),
        target_1=result.get("target_1"),
        rrr=result.get("rrr"),
        trigger_reason=result.get("trigger_reason"),
        rejection_reason=result.get("rejection_reason"),
        evidence=result.get("evidence"),
        score_components=result.get("score_components"),
        created_at=result["created_at"],
    )
