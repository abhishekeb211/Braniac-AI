"""
Automation & Bots Router.
Enables management of no-code automation rules, bot instances, safety controls, and logs.
"""

from __future__ import annotations

import logging
from typing import Optional, List, Dict, Any
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query, Body, WebSocket, WebSocketDisconnect
from pydantic import BaseModel, Field
from sqlalchemy import select, desc, delete
from sqlalchemy.ext.asyncio import AsyncSession

from market_ai.db.session import get_db
from market_ai.db.models import AutomationRule, Bot, BotLog, Asset
from market_ai.automation.bot_engine import BotEngine
from market_ai.automation.rule_engine import RuleEngine
from market_ai.data.quality.live_gate import LiveDataQualityError
from market_ai.risk.profile_engine import get_low_risk_engine

logger = logging.getLogger(__name__)
router = APIRouter()

SUPPORTED_BOT_TYPES = frozenset({"dca", "grid", "signal", "alert_to_order", "rebalancing", "trailing_stop"})

# ── Pydantic Schemas ──────────────────────────────────────────────────────────

class RuleCreate(BaseModel):
    name: str = Field(..., max_length=128)
    asset_id: int
    trigger_type: str = Field(..., description="price_cross | indicator_condition | pnl_level")
    trigger_config: Dict[str, Any] = Field(
        ..., json_schema_extra={"example": {"value": 150.0, "direction": "above"}}
    )
    action_type: str = Field(..., description="alert | order | webhook")
    action_config: Dict[str, Any] = Field(
        ..., json_schema_extra={"example": {"side": "BUY", "qty": 10}}
    )
    is_active: bool = True

class RuleResponse(BaseModel):
    id: int
    user_id: Optional[int]
    name: str
    asset_id: int
    trigger_type: str
    trigger_config: Dict[str, Any]
    action_type: str
    action_config: Dict[str, Any]
    is_active: bool
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class BotCreate(BaseModel):
    name: str = Field(..., max_length=128)
    bot_type: str = Field(..., description="grid | dca | signal | alert_to_order | rebalancing | trailing_stop")
    asset_id: int
    config: Dict[str, Any] = Field(
        ..., json_schema_extra={"example": {"qty": 1.0, "interval": "daily"}}
    )
    safety_settings: Dict[str, Any] = Field(
        ...,
        json_schema_extra={"example": {"daily_order_limit": 10, "max_loss_limit": 100.0, "max_position_size": 50.0}}
    )

class BotResponse(BaseModel):
    id: int
    user_id: Optional[int]
    name: str
    bot_type: str
    asset_id: int
    status: str
    config: Dict[str, Any]
    safety_settings: Dict[str, Any]
    current_state: Optional[Dict[str, Any]]
    is_active: bool
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class BotLogResponse(BaseModel):
    id: int
    bot_id: Optional[int]
    rule_id: Optional[int]
    log_type: str
    message: str
    payload: Dict[str, Any]
    created_at: datetime

    model_config = {"from_attributes": True}


# ── Automation Rules Endpoints ────────────────────────────────────────────────

@router.post("/rules", response_model=RuleResponse, status_code=201)
async def create_rule(payload: RuleCreate, db: AsyncSession = Depends(get_db)):
    """Create a new no-code automation rule."""
    # Verify asset exists
    asset_stmt = select(Asset).where(Asset.id == payload.asset_id)
    asset_res = await db.execute(asset_stmt)
    if not asset_res.scalar_one_or_none():
        raise HTTPException(status_code=404, detail=f"Asset {payload.asset_id} not found.")

    rule = AutomationRule(
        name=payload.name,
        asset_id=payload.asset_id,
        trigger_type=payload.trigger_type,
        trigger_config=payload.trigger_config,
        action_type=payload.action_type,
        action_config=payload.action_config,
        is_active=payload.is_active,
    )
    db.add(rule)
    await db.commit()
    await db.refresh(rule)

    await BotEngine.create_log(
        db, "info", f"Created automation rule '{rule.name}' for asset ID {rule.asset_id}.", rule_id=rule.id
    )
    return rule


@router.get("/rules", response_model=List[RuleResponse])
async def list_rules(
    asset_id: Optional[int] = Query(None),
    is_active: Optional[bool] = Query(None),
    db: AsyncSession = Depends(get_db)
):
    """List all automation rules."""
    stmt = select(AutomationRule).order_by(AutomationRule.created_at.desc())
    if asset_id is not None:
        stmt = stmt.where(AutomationRule.asset_id == asset_id)
    if is_active is not None:
        stmt = stmt.where(AutomationRule.is_active == is_active)

    res = await db.execute(stmt)
    return res.scalars().all()


@router.get("/rules/{rule_id}", response_model=RuleResponse)
async def get_rule(rule_id: int, db: AsyncSession = Depends(get_db)):
    """Get detail of a specific automation rule."""
    stmt = select(AutomationRule).where(AutomationRule.id == rule_id)
    res = await db.execute(stmt)
    rule = res.scalar_one_or_none()
    if not rule:
        raise HTTPException(status_code=404, detail=f"Rule {rule_id} not found.")
    return rule


@router.put("/rules/{rule_id}", response_model=RuleResponse)
async def update_rule(
    rule_id: int,
    payload: RuleCreate,
    db: AsyncSession = Depends(get_db)
):
    """Update an automation rule."""
    stmt = select(AutomationRule).where(AutomationRule.id == rule_id)
    res = await db.execute(stmt)
    rule = res.scalar_one_or_none()
    if not rule:
        raise HTTPException(status_code=404, detail=f"Rule {rule_id} not found.")

    rule.name = payload.name
    rule.trigger_type = payload.trigger_type
    rule.trigger_config = payload.trigger_config
    rule.action_type = payload.action_type
    rule.action_config = payload.action_config
    rule.is_active = payload.is_active

    await db.commit()
    await db.refresh(rule)

    await BotEngine.create_log(
        db, "info", f"Updated automation rule '{rule.name}'.", rule_id=rule.id
    )
    return rule


@router.delete("/rules/{rule_id}")
async def delete_rule(rule_id: int, db: AsyncSession = Depends(get_db)):
    """Delete an automation rule."""
    stmt = delete(AutomationRule).where(AutomationRule.id == rule_id)
    res = await db.execute(stmt)
    if res.rowcount == 0:
         raise HTTPException(status_code=404, detail=f"Rule {rule_id} not found.")
    await db.commit()
    return {"status": "success", "message": f"Rule {rule_id} successfully deleted."}


@router.post("/rules/{rule_id}/evaluate")
async def evaluate_rule_endpoint(
    rule_id: int,
    current_price: float = Query(..., description="Simulated current asset price"),
    current_pnl: float = Query(0.0, description="Simulated active position P&L"),
    db: AsyncSession = Depends(get_db)
):
    """Manually trigger evaluation of a single rule."""
    stmt = select(AutomationRule).where(AutomationRule.id == rule_id)
    res = await db.execute(stmt)
    rule = res.scalar_one_or_none()
    if not rule:
        raise HTTPException(status_code=404, detail=f"Rule {rule_id} not found.")

    if not rule.is_active:
         return {"status": "skipped", "reason": "Rule is inactive."}

    triggered = await RuleEngine._check_trigger(db, rule, current_price, current_pnl)
    if triggered:
        try:
            action_res = await RuleEngine._execute_action(db, rule, current_price)
        except LiveDataQualityError as exc:
            raise HTTPException(status_code=409, detail=exc.detail)
        return {"triggered": True, "action_result": action_res}

    return {"triggered": False, "message": "Trigger condition not met."}


# ── Bot Management Endpoints ─────────────────────────────────────────────────

@router.post("/bots", response_model=BotResponse, status_code=201)
async def create_bot(payload: BotCreate, db: AsyncSession = Depends(get_db)):
    """Create a new trading bot."""
    if payload.bot_type.lower() not in SUPPORTED_BOT_TYPES:
        raise HTTPException(
            status_code=422,
            detail=f"Unsupported bot_type '{payload.bot_type}'. Allowed: {sorted(SUPPORTED_BOT_TYPES)}",
        )
    # Verify asset
    asset_stmt = select(Asset).where(Asset.id == payload.asset_id)
    asset_res = await db.execute(asset_stmt)
    if not asset_res.scalar_one_or_none():
         raise HTTPException(status_code=404, detail=f"Asset {payload.asset_id} not found.")

    bot = Bot(
        name=payload.name,
        bot_type=payload.bot_type,
        asset_id=payload.asset_id,
        status="paused",
        config=payload.config,
        safety_settings=get_low_risk_engine().enforce_bot_safety_settings(payload.safety_settings),
        current_state={},
    )
    db.add(bot)
    await db.commit()
    await db.refresh(bot)

    await BotEngine.create_log(
        db, "info", f"Initialized bot '{bot.name}' of type {bot.bot_type}.", bot_id=bot.id
    )
    return bot


@router.get("/bots", response_model=List[BotResponse])
async def list_bots(
    bot_type: Optional[str] = Query(None),
    status: Optional[str] = Query(None),
    db: AsyncSession = Depends(get_db)
):
    """List all bots."""
    stmt = select(Bot).order_by(Bot.created_at.desc())
    if bot_type:
        stmt = stmt.where(Bot.bot_type == bot_type)
    if status:
        stmt = stmt.where(Bot.status == status)

    res = await db.execute(stmt)
    return res.scalars().all()


@router.get("/bots/{bot_id}", response_model=BotResponse)
async def get_bot(bot_id: int, db: AsyncSession = Depends(get_db)):
    """Get detail of a specific bot."""
    stmt = select(Bot).where(Bot.id == bot_id)
    res = await db.execute(stmt)
    bot = res.scalar_one_or_none()
    if not bot:
        raise HTTPException(status_code=404, detail=f"Bot {bot_id} not found.")
    return bot


@router.post("/bots/{bot_id}/pause", response_model=BotResponse)
async def pause_bot(bot_id: int, db: AsyncSession = Depends(get_db)):
    """Pause a running bot."""
    stmt = select(Bot).where(Bot.id == bot_id)
    res = await db.execute(stmt)
    bot = res.scalar_one_or_none()
    if not bot:
        raise HTTPException(status_code=404, detail=f"Bot {bot_id} not found.")

    if bot.status != "running":
        raise HTTPException(status_code=400, detail=f"Bot is not running (current status: {bot.status}).")

    bot.status = "paused"
    await db.commit()
    await db.refresh(bot)

    await BotEngine.create_log(db, "info", f"Bot '{bot.name}' paused by user.", bot_id=bot.id)
    return bot


@router.post("/bots/{bot_id}/resume", response_model=BotResponse)
async def resume_bot(bot_id: int, db: AsyncSession = Depends(get_db)):
    """Resume a paused bot."""
    stmt = select(Bot).where(Bot.id == bot_id)
    res = await db.execute(stmt)
    bot = res.scalar_one_or_none()
    if not bot:
        raise HTTPException(status_code=404, detail=f"Bot {bot_id} not found.")

    if bot.status == "running":
        return bot

    bot.status = "running"
    await db.commit()
    await db.refresh(bot)

    await BotEngine.create_log(db, "info", f"Bot '{bot.name}' resumed/started by user.", bot_id=bot.id)
    return bot


@router.post("/bots/{bot_id}/step")
async def execute_bot_step(
    bot_id: int,
    current_price: float = Query(..., description="Current simulated asset price"),
    db: AsyncSession = Depends(get_db)
):
    """Trigger a single step execution of a bot using a mock price."""
    try:
        res = await BotEngine.run_step(db, bot_id, current_price)
        return res
    except LiveDataQualityError as e:
        raise HTTPException(status_code=409, detail=e.detail)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


@router.get("/bots/{bot_id}/logs", response_model=List[BotLogResponse])
async def get_bot_logs(
    bot_id: int,
    limit: int = Query(50, ge=1, le=500),
    db: AsyncSession = Depends(get_db)
):
    """Fetch logs for a specific bot."""
    stmt = (
        select(BotLog)
        .where(BotLog.bot_id == bot_id)
        .order_by(BotLog.created_at.desc())
        .limit(limit)
    )
    res = await db.execute(stmt)
    return res.scalars().all()


# ── Global Safety Controls Endpoints ──────────────────────────────────────────

@router.post("/kill-switch")
async def trigger_kill_switch_endpoint(db: AsyncSession = Depends(get_db)):
    """
    Global safety kill switch.
    Immediately pauses all running bots and liquidates positions.
    """
    res = await BotEngine.global_kill_switch(db)
    return {
        "status": "success",
        "message": f"Global kill switch engaged. Paused {res['stopped_bots_count']} running bots.",
        "details": res
    }


# ── WebSocket Manager and Stream ──────────────────────────────────────────────

class ConnectionManager:
    """Manages active websocket connections for real-time streaming of bot events and logs."""
    def __init__(self):
        self.active_connections: list[WebSocket] = []

    async def connect(self, websocket: WebSocket):
        await websocket.accept()
        self.active_connections.append(websocket)

    def disconnect(self, websocket: WebSocket):
        if websocket in self.active_connections:
            self.active_connections.remove(websocket)

    async def broadcast(self, message: dict):
        for connection in self.active_connections:
            try:
                await connection.send_json(message)
            except Exception:
                # Connection might be closed
                pass

manager = ConnectionManager()


@router.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    """
    WebSocket endpoint for real-time streaming of bot states, trade events, and safety logs.
    """
    await manager.connect(websocket)
    try:
        # Loop to keep the connection open
        while True:
            # Receive data if client sends anything (e.g., subscription requests)
            data = await websocket.receive_json()
            await websocket.send_json({"status": "received", "data": data})
    except WebSocketDisconnect:
        manager.disconnect(websocket)
    except Exception as e:
        logger.error(f"WebSocket error: {e}", exc_info=True)
        manager.disconnect(websocket)
