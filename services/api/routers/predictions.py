"""
Predictions router.

GET  /api/v1/predictions/{internal_symbol}
GET  /api/v1/predictions/{internal_symbol}/latest
"""

from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from market_ai.db.session import get_db
from market_ai.db.models import Asset, Prediction

router = APIRouter()


class PredictionResponse(BaseModel):
    id: int
    asset_id: int
    model_name: str
    model_version: Optional[str]
    prediction_date: str
    horizon_days: int
    direction_prob: Optional[float]
    predicted_return: Optional[float]
    confidence: Optional[float]

    model_config = {"from_attributes": True}


@router.get("/{internal_symbol}", response_model=list[PredictionResponse])
async def get_predictions(
    internal_symbol: str,
    model_name: Optional[str] = Query(None),
    limit: int = Query(20, ge=1, le=200),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(Asset).where(Asset.internal_symbol == internal_symbol)
    )
    asset = result.scalar_one_or_none()
    if not asset:
        raise HTTPException(status_code=404, detail=f"Asset '{internal_symbol}' not found.")

    stmt = (
        select(Prediction)
        .where(Prediction.asset_id == asset.id)
        .order_by(Prediction.prediction_date.desc())
        .limit(limit)
    )
    if model_name:
        stmt = stmt.where(Prediction.model_name == model_name)

    preds = (await db.execute(stmt)).scalars().all()
    return [
        PredictionResponse(
            id=p.id,
            asset_id=p.asset_id,
            model_name=p.model_name,
            model_version=p.model_version,
            prediction_date=str(p.prediction_date.date()),
            horizon_days=p.horizon_days or 1,
            direction_prob=p.direction_prob,
            predicted_return=p.predicted_return,
            confidence=p.confidence,
        )
        for p in preds
    ]


@router.get("/{internal_symbol}/latest", response_model=Optional[PredictionResponse])
async def get_latest_prediction(
    internal_symbol: str,
    model_name: Optional[str] = Query(None),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(Asset).where(Asset.internal_symbol == internal_symbol)
    )
    asset = result.scalar_one_or_none()
    if not asset:
        raise HTTPException(status_code=404, detail=f"Asset '{internal_symbol}' not found.")

    stmt = (
        select(Prediction)
        .where(Prediction.asset_id == asset.id)
        .order_by(Prediction.prediction_date.desc())
        .limit(1)
    )
    if model_name:
        stmt = stmt.where(Prediction.model_name == model_name)

    pred = (await db.execute(stmt)).scalar_one_or_none()
    if not pred:
        return None
    return PredictionResponse(
        id=pred.id,
        asset_id=pred.asset_id,
        model_name=pred.model_name,
        model_version=pred.model_version,
        prediction_date=str(pred.prediction_date.date()),
        horizon_days=pred.horizon_days or 1,
        direction_prob=pred.direction_prob,
        predicted_return=pred.predicted_return,
        confidence=pred.confidence,
    )
