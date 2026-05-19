"""
Audit router — query data lineage.

GET /api/v1/audit/data-sources
GET /api/v1/audit/data-sources/{internal_symbol}
"""

from __future__ import annotations

from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from market_ai.db.session import get_db
from market_ai.db.models import DataSourceAudit, Asset, Signal

router = APIRouter()


class AuditResponse(BaseModel):
    id: int
    asset_id: Optional[int]
    source: str
    provider_symbol: str
    data_type: str
    rows_fetched: Optional[int]
    rows_inserted: Optional[int]
    status: str
    error_message: Optional[str]
    fetched_at: datetime

    model_config = {"from_attributes": True}


@router.get("/data-sources", response_model=list[AuditResponse])
async def list_audit_rows(
    source: Optional[str] = Query(None),
    status: Optional[str] = Query(None),
    limit: int = Query(50, ge=1, le=500),
    db: AsyncSession = Depends(get_db),
):
    """Return recent data ingestion audit rows, optionally filtered by source or status."""
    stmt = select(DataSourceAudit).order_by(DataSourceAudit.fetched_at.desc()).limit(limit)
    if source:
        stmt = stmt.where(DataSourceAudit.source == source)
    if status:
        stmt = stmt.where(DataSourceAudit.status == status)
    rows = (await db.execute(stmt)).scalars().all()
    return rows


@router.get("/data-sources/{internal_symbol}", response_model=list[AuditResponse])
async def audit_for_asset(
    internal_symbol: str,
    limit: int = Query(20, ge=1, le=200),
    db: AsyncSession = Depends(get_db),
):
    """Return audit rows for a specific asset."""
    result = await db.execute(
        select(Asset).where(Asset.internal_symbol == internal_symbol)
    )
    asset = result.scalar_one_or_none()
    if not asset:
        return []
    rows = (
        await db.execute(
            select(DataSourceAudit)
            .where(DataSourceAudit.asset_id == asset.id)
            .order_by(DataSourceAudit.fetched_at.desc())
            .limit(limit)
        )
    ).scalars().all()
    return rows


@router.get("/signals")
async def list_signals(
    internal_symbol: Optional[str] = Query(None),
    limit: int = Query(50, ge=1, le=500),
    db: AsyncSession = Depends(get_db),
):
    """Return recent AI signals across the platform."""
    stmt = select(Signal).order_by(Signal.created_at.desc()).limit(limit)
    
    if internal_symbol:
        asset_res = await db.execute(select(Asset.id).where(Asset.internal_symbol == internal_symbol))
        asset_id = asset_res.scalar_one_or_none()
        if asset_id:
            stmt = stmt.where(Signal.asset_id == asset_id)
        else:
            return []
            
    rows = (await db.execute(stmt)).scalars().all()
    return [
        {
            "id": r.id,
            "asset_id": r.asset_id,
            "signal": r.signal,
            "action_class": r.action_class,
            "confidence": r.confidence,
            "explanation": r.explanation,
            "risk_flags": r.risk_flags,
            "created_at": r.created_at.isoformat()
        }
        for r in rows
    ]
