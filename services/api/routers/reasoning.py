"""
Reasoning router — unified agent decision endpoint.

POST /api/v1/reasoning/decision
POST /api/v1/reasoning/crypto/market-state
POST /api/v1/reasoning/india/market-state
"""

from __future__ import annotations

import logging
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from market_ai.db.session import get_db
from market_ai.db.models import Asset
from market_ai.data.assets.asset_resolver import resolve_to_record, AssetNotFoundError
from market_ai.data.quality.live_gate import LiveDataQualityError, assert_live_quality_allowed
from market_ai.agents.orchestrator import AgenticOrchestrator

logger = logging.getLogger(__name__)
router = APIRouter()


class DecisionRequest(BaseModel):
    symbol: str = Field(..., description="Any supported symbol")
    model_name: str = Field("ensemble_v1", description="Model to use for prediction")
    force_recompute: bool = Field(False, description="Bypass saved prediction/signal cache and recompute")
    freshness_minutes: int = Field(1440, ge=1, le=43200, description="Saved-result freshness window")


class DecisionResponse(BaseModel):
    symbol: str
    display_name: Optional[str] = None
    asset_type: Optional[str] = None
    signal: Optional[str] = None
    action_class: str
    confidence: float
    direction_prob: float
    predicted_return: Optional[float] = None
    risk_flags: list[str]
    model_name: str
    sentiment: Optional[dict] = None
    live_trading_enabled: bool
    timestamp: str


@router.post("/decision", response_model=DecisionResponse)
async def get_decision(
    payload: DecisionRequest,
    db: AsyncSession = Depends(get_db),
):
    """Run the full agentic reasoning pipeline for a symbol."""
    try:
        try:
            record = resolve_to_record(payload.symbol)
        except AssetNotFoundError as exc:
            raise HTTPException(status_code=404, detail=str(exc))

        asset = (
            await db.execute(select(Asset).where(Asset.internal_symbol == record["internal_symbol"]))
        ).scalar_one_or_none()
        if asset is None:
            raise HTTPException(status_code=404, detail=f"Asset not found in DB: {record['internal_symbol']}")

        try:
            await assert_live_quality_allowed(db, asset.id)
        except LiveDataQualityError as exc:
            raise HTTPException(status_code=409, detail=exc.detail)

        from market_ai.agents.decision_agent import DecisionAgent
        agent = DecisionAgent(db)
        result = await agent.run(
            payload.symbol,
            model_name=payload.model_name,
            force_recompute=payload.force_recompute,
            freshness_minutes=payload.freshness_minutes,
        )

        if "error" in result:
            raise HTTPException(status_code=422, detail=result["error"])

        return DecisionResponse(**result)
    except HTTPException as exc:
        raise exc
    except Exception as exc:
        logger.exception("Unhandled error in get_decision: %s", exc)
        raise HTTPException(status_code=500, detail=f"Unhandled error: {exc}")


@router.post("/decision/agentic")
async def get_agentic_decision(
    payload: DecisionRequest,
    db: AsyncSession = Depends(get_db),
):
    """
    Run the Phase 11 LangGraph multi-agent reasoning workflow.
    """
    try:
        try:
            record = resolve_to_record(payload.symbol)
        except AssetNotFoundError as exc:
            raise HTTPException(status_code=404, detail=str(exc))

        asset = (
            await db.execute(select(Asset).where(Asset.internal_symbol == record["internal_symbol"]))
        ).scalar_one_or_none()
        if asset is None:
            raise HTTPException(status_code=404, detail=f"Asset not found in DB: {record['internal_symbol']}")

        try:
            await assert_live_quality_allowed(db, asset.id)
        except LiveDataQualityError as exc:
            raise HTTPException(status_code=409, detail=exc.detail)

        orchestrator = AgenticOrchestrator(db)
        return await orchestrator.run(payload.symbol)
    except HTTPException as exc:
        raise exc
    except Exception as exc:
        logger.exception("Unhandled error in get_agentic_decision: %s", exc)
        raise HTTPException(status_code=500, detail=f"Unhandled error: {exc}")


class MarketStateRequest(BaseModel):
    symbol: Optional[str] = None


@router.post("/crypto/market-state")
async def crypto_market_state(
    payload: MarketStateRequest,
    db: AsyncSession = Depends(get_db),
):
    """Return crypto-specific liquidity, volatility, and BTC dominance context."""
    from market_ai.agents.market_context_agent import MarketContextAgent
    agent = MarketContextAgent(db)
    return await agent.get_crypto_context()


@router.post("/india/market-state")
async def india_market_state(
    payload: MarketStateRequest,
    db: AsyncSession = Depends(get_db),
):
    """Return Indian market index, sector, and volatility context."""
    from market_ai.agents.market_context_agent import MarketContextAgent
    agent = MarketContextAgent(db)
    return await agent.get_india_context()
