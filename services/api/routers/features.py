"""
Features router.

POST /api/v1/features/build          Build + store features for a symbol
GET  /api/v1/features/{symbol}       Latest feature values (wide dict)
GET  /api/v1/features/{symbol}/history  Feature time-series for one feature name
"""

from __future__ import annotations

import logging
from datetime import date
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, desc

from market_ai.db.session import get_db
from market_ai.db.models import Asset, Feature, DataQualityCheck
from market_ai.data.assets.asset_resolver import resolve_to_record, AssetNotFoundError
from market_ai.features.feature_builder import FeatureBuilder

logger = logging.getLogger(__name__)
router = APIRouter()


class BuildRequest(BaseModel):
    symbol: str = Field(..., description="Any supported symbol")
    lookback_days: int = Field(400, ge=30, le=1000)
    overwrite: bool = Field(False, description="Delete existing features before inserting")


class BuildResponse(BaseModel):
    symbol: str
    rows_inserted: int
    quality_status: Optional[str] = None
    quality_issues: list[dict] = Field(default_factory=list)


@router.post("/build", response_model=BuildResponse, status_code=202)
async def build_features(
    payload: BuildRequest,
    db: AsyncSession = Depends(get_db),
):
    """Trigger feature computation and persistence for a symbol."""
    try:
        record = resolve_to_record(payload.symbol)
    except AssetNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc))

    asset_result = await db.execute(
        select(Asset).where(Asset.internal_symbol == record["internal_symbol"])
    )
    asset = asset_result.scalar_one_or_none()
    if asset is None:
        raise HTTPException(
            status_code=404,
            detail=f"{record["internal_symbol"]} is not yet registered in the DB. "
                   "Call POST /api/v1/assets/register first.",
        )

    builder = FeatureBuilder(db)
    rows = await builder.build_and_store(
        asset,
        lookback_days=payload.lookback_days,
        overwrite=payload.overwrite,
    )
    quality = (
        await db.execute(
            select(DataQualityCheck)
            .where(DataQualityCheck.asset_id == asset.id)
            .order_by(desc(DataQualityCheck.checked_at), desc(DataQualityCheck.check_date))
            .limit(1)
        )
    ).scalar_one_or_none()
    return BuildResponse(
        symbol=record["internal_symbol"],
        rows_inserted=rows,
        quality_status=quality.status if quality else None,
        quality_issues=quality.issues if quality and isinstance(quality.issues, list) else [],
    )


@router.get("/{symbol}")
async def get_latest_features(
    symbol: str,
    db: AsyncSession = Depends(get_db),
):
    """Return the most recent feature row as a flat key-value dict."""
    try:
        record = resolve_to_record(symbol)
    except AssetNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc))

    asset_result = await db.execute(
        select(Asset).where(Asset.internal_symbol == record["internal_symbol"])
    )
    asset = asset_result.scalar_one_or_none()
    if asset is None:
        raise HTTPException(status_code=404, detail=f"Asset {record["internal_symbol"]} not in DB.")

    # Get the latest feature_date
    latest_result = await db.execute(
        select(Feature.feature_date)
        .where(Feature.asset_id == asset.id)
        .order_by(Feature.feature_date.desc())
        .limit(1)
    )
    latest_date = latest_result.scalar_one_or_none()
    if latest_date is None:
        raise HTTPException(status_code=404, detail=f"No features computed for {record["internal_symbol"]}.")

    rows_result = await db.execute(
        select(Feature)
        .where(Feature.asset_id == asset.id, Feature.feature_date == latest_date)
    )
    rows = rows_result.scalars().all()
    features = {r.feature_name: r.value for r in rows}
    return {"symbol": record["internal_symbol"], "feature_date": latest_date.isoformat(), "features": features}


@router.get("/{symbol}/history")
async def get_feature_history(
    symbol: str,
    feature_name: str = Query(..., description="Feature name, e.g. rsi_14"),
    since: Optional[date] = Query(None, description="Start date (YYYY-MM-DD)"),
    db: AsyncSession = Depends(get_db),
):
    """Return time-series values for a single feature."""
    try:
        record = resolve_to_record(symbol)
    except AssetNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc))

    asset_result = await db.execute(
        select(Asset).where(Asset.internal_symbol == record["internal_symbol"])
    )
    asset = asset_result.scalar_one_or_none()
    if asset is None:
        raise HTTPException(status_code=404, detail=f"Asset {record["internal_symbol"]} not in DB.")

    stmt = (
        select(Feature)
        .where(Feature.asset_id == asset.id, Feature.feature_name == feature_name)
        .order_by(Feature.feature_date.asc())
    )
    if since:
        stmt = stmt.where(Feature.feature_date >= since)

    rows_result = await db.execute(stmt)
    rows = rows_result.scalars().all()
    if not rows:
        raise HTTPException(status_code=404, detail=f"No data for feature '{feature_name}' on {record["internal_symbol"]}.")

    series = [{"date": r.feature_date.isoformat(), "value": r.value} for r in rows]
    return {"symbol": record["internal_symbol"], "feature_name": feature_name, "series": series}
