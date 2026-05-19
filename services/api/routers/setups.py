"""
Trading Setups Router — Phase 33.
Allows analysts to review, validate, and promote setups.
"""

from __future__ import annotations

import logging
from typing import Optional, List
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import select, desc, update
from sqlalchemy.ext.asyncio import AsyncSession

from market_ai.db.session import get_db
from market_ai.db.models import TradingSetup, AuditLog

logger = logging.getLogger(__name__)
router = APIRouter()

# ── Schemas ───────────────────────────────────────────────────────────────────

class SetupSummary(BaseModel):
    id: int
    asset_id: int
    template_name: str
    status: str
    star_rating: Optional[int]
    checklist_score: Optional[int]
    entry_price: Optional[float]
    stop_loss: Optional[float]
    target_1: Optional[float]
    rrr: Optional[float]
    created_at: datetime

    model_config = {"from_attributes": True}

class PromotionRequest(BaseModel):
    status: str = Field(..., pattern="^(validated|rejected|watchlist_only)$")
    override_reason: Optional[str] = None
    analyst_id: Optional[int] = None

class PromotionResponse(BaseModel):
    setup_id: int
    new_status: str
    message: str

# ── Endpoints ─────────────────────────────────────────────────────────────────

@router.get("/", response_model=List[SetupSummary])
async def list_setups(
    status: Optional[str] = Query(None),
    asset_id: Optional[int] = Query(None),
    limit: int = Query(50, ge=1, le=500),
    db: AsyncSession = Depends(get_db)
):
    """List recent trading setups."""
    stmt = select(TradingSetup).order_by(desc(TradingSetup.created_at)).limit(limit)
    if status:
        stmt = stmt.where(TradingSetup.status == status)
    if asset_id:
        stmt = stmt.where(TradingSetup.asset_id == asset_id)
        
    result = await db.execute(stmt)
    return result.scalars().all()

@router.post("/{setup_id}/promote", response_model=PromotionResponse)
async def promote_setup(
    setup_id: int,
    payload: PromotionRequest,
    db: AsyncSession = Depends(get_db)
):
    """
    Manually promote or reject a setup.
    Records the action in the AuditLog.
    """
    stmt = select(TradingSetup).where(TradingSetup.id == setup_id)
    result = await db.execute(stmt)
    setup = result.scalar_one_or_none()
    
    if not setup:
        raise HTTPException(status_code=404, detail=f"Setup {setup_id} not found.")

    old_status = setup.status
    setup.status = payload.status
    
    if payload.override_reason:
        setup.invalidation_text = f"Manual Override: {payload.override_reason}"

    # Audit Trail
    audit = AuditLog(
        user_id=payload.analyst_id,
        action="promote_setup",
        entity_id=str(setup_id),
        payload={
            "old_status": old_status,
            "new_status": payload.status,
            "reason": payload.override_reason
        },
        ip_addr="system"
    )
    db.add(audit)
    await db.commit()
    
    return PromotionResponse(
        setup_id=setup_id,
        new_status=payload.status,
        message=f"Setup {setup_id} successfully transitioned from {old_status} to {payload.status}."
    )
