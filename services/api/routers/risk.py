from __future__ import annotations

import logging
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from market_ai.risk.calculator import calculate_risk_reward, calculate_position_size

logger = logging.getLogger(__name__)
router = APIRouter()

class RiskRewardRequest(BaseModel):
    entry: float
    target: float
    stop_loss: float

class PositionSizeRequest(BaseModel):
    capital: float
    risk_pct: float
    entry: float
    stop_loss: float

@router.post("/risk-reward")
async def get_risk_reward(payload: RiskRewardRequest):
    try:
        return calculate_risk_reward(payload.entry, payload.target, payload.stop_loss)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

@router.post("/position-size")
async def get_position_size(payload: PositionSizeRequest):
    try:
        return calculate_position_size(payload.capital, payload.risk_pct, payload.entry, payload.stop_loss)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
