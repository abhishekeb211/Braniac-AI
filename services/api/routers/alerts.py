from __future__ import annotations

import logging
from datetime import datetime
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Path
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, desc

from market_ai.db.session import get_db
from market_ai.db.models import AutomationRule, Asset
from market_ai.data.assets.asset_resolver import AssetNotFoundError, resolve_to_record

logger = logging.getLogger(__name__)
router = APIRouter()

class AlertCreate(BaseModel):
    symbol: str
    alert_type: str  # price_above, price_below
    price: float
    description: str

class AlertItem(BaseModel):
    id: int
    symbol: str
    alert_type: str
    price: float
    description: str
    status: str
    created_at: str


def _normalize_alert_type(alert_type: str) -> str:
    normalized = alert_type.lower()
    if normalized == "buy":
        return "price_above"
    if normalized == "sell":
        return "price_below"
    if normalized in {"price_above", "price_below"}:
        return normalized
    raise HTTPException(status_code=422, detail="alert_type must be price_above, price_below, BUY, or SELL.")

@router.post("/add", response_model=AlertItem)
async def add_alert(payload: AlertCreate, db: AsyncSession = Depends(get_db)):
    try:
        record = resolve_to_record(payload.symbol)
    except AssetNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
        
    asset = (await db.execute(select(Asset).where(Asset.internal_symbol == record["internal_symbol"]))).scalar_one_or_none()
    if asset is None:
        raise HTTPException(status_code=404, detail=f"Asset '{record['internal_symbol']}' not found.")

    trigger_type = _normalize_alert_type(payload.alert_type)
    rule = AutomationRule(
        name=f"{record['internal_symbol']} {trigger_type} {payload.price}",
        asset_id=asset.id,
        trigger_type=trigger_type,
        trigger_config={"price": payload.price},
        action_type="alert",
        action_config={"description": payload.description},
        is_active=True
    )
    db.add(rule)
    await db.commit()
    await db.refresh(rule)
    
    return AlertItem(
        id=rule.id,
        symbol=payload.symbol,
        alert_type=rule.trigger_type,
        price=payload.price,
        description=payload.description,
        status="ACTIVE" if rule.is_active else "INACTIVE",
        created_at=rule.created_at.isoformat()
    )

@router.get("/history", response_model=List[AlertItem])
async def get_alerts_history(db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(AutomationRule, Asset)
        .join(Asset, AutomationRule.asset_id == Asset.id)
        .where(AutomationRule.action_type == "alert")
        .order_by(desc(AutomationRule.created_at))
    )
    rules = result.all()
    
    output = []
    for rule, asset in rules:
        output.append(AlertItem(
            id=rule.id,
            symbol=asset.internal_symbol,
            alert_type=rule.trigger_type,
            price=rule.trigger_config.get("price", 0.0),
            description=rule.action_config.get("description", ""),
            status="ACTIVE" if rule.is_active else "INACTIVE",
            created_at=rule.created_at.isoformat()
        ))
    return output

@router.delete("/{id}")
async def delete_alert_record(id: int = Path(...), db: AsyncSession = Depends(get_db)):
    rule = await db.get(AutomationRule, id)
    if not rule or rule.action_type != "alert":
        raise HTTPException(status_code=404, detail="Alert not found")
        
    await db.delete(rule)
    await db.commit()
    return {"status": "success", "detail": f"Alert {id} deleted"}
