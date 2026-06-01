from __future__ import annotations

import logging
from typing import Optional, List, Dict, Any
from datetime import datetime, timezone, timedelta
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import select, desc, update, func
from sqlalchemy.ext.asyncio import AsyncSession

from market_ai.db.session import get_db
from market_ai.db.models import PaperTrade, Asset, Bot, BotLog, Signal
from market_ai.data.assets.asset_resolver import AssetNotFoundError, resolve_to_record
from market_ai.data.quality.live_gate import LiveDataQualityError, assert_live_quality_allowed
from market_ai.risk.profile_engine import LOW_RISK, get_low_risk_engine
from market_ai.safety.state import safety_state
from market_ai.signals.contract import SignalValue, normalize_signal

logger = logging.getLogger(__name__)
router = APIRouter()

# ── Schemas ───────────────────────────────────────────────────────────────────

class PaperTradeSummary(BaseModel):
    id: int
    bot_name: str
    symbol: str
    direction: str
    entry_price: float
    exit_price: Optional[float]
    points_pnl: float
    reasoning: str
    status: str
    risk_profile: str
    created_at: str
    closed_at: Optional[str]

    model_config = {"from_attributes": True}

class DashboardStats(BaseModel):
    total_points_pnl: float
    daily_points_pnl: float
    win_rate: float
    active_trades_count: int
    kill_switch_active: bool
    bot_lock_active: bool
    is_drawdown_breached: bool
    daily_limit_points: float

class BotPerformance(BaseModel):
    id: int
    name: str
    bot_type: str
    status: str
    points_pnl: float
    trades_count: int
    win_rate: float
    risk_violations: int

class SafetyStateUpdate(BaseModel):
    active: bool

class TriggerTradeRequest(BaseModel):
    symbol: Optional[str] = Field(None, description="Optional symbol; latest executable signal is used when omitted")
    signal_id: Optional[int] = None
    bot_id: Optional[int] = None
    current_price: Optional[float] = None

# ── Endpoints ─────────────────────────────────────────────────────────────────

@router.get("/history", response_model=List[PaperTradeSummary])
async def get_paper_trades_history(
    limit: int = Query(50, ge=1, le=500),
    db: AsyncSession = Depends(get_db)
):
    """Retrieve all paper trades joined with bot names and asset symbols."""
    stmt = (
        select(PaperTrade, Bot.name, Asset.internal_symbol)
        .join(Bot, PaperTrade.bot_id == Bot.id)
        .join(Asset, PaperTrade.asset_id == Asset.id)
        .order_by(desc(PaperTrade.created_at))
        .limit(limit)
    )
    result = await db.execute(stmt)
    history = []
    for row in result:
        pt, bot_name, symbol = row
        history.append(
            PaperTradeSummary(
                id=pt.id,
                bot_name=bot_name,
                symbol=symbol,
                direction=pt.direction,
                entry_price=float(pt.entry_price),
                exit_price=float(pt.exit_price) if pt.exit_price else None,
                points_pnl=float(pt.points_pnl),
                reasoning=pt.reasoning,
                status=pt.status,
                risk_profile=pt.risk_profile,
                created_at=pt.created_at.strftime("[%H:%M:%S]") if pt.created_at else "",
                closed_at=pt.closed_at.strftime("[%H:%M:%S]") if pt.closed_at else None
            )
        )
    return history


@router.get("/dashboard", response_model=DashboardStats)
async def get_dashboard_stats(db: AsyncSession = Depends(get_db)):
    """Fetch aggregated statistics for the daily P&L dashboard."""
    # Compute points P&L
    stmt = select(PaperTrade)
    result = await db.execute(stmt)
    trades = [r[0] for r in result]

    closed_trades = [t for t in trades if t.status == "CLOSED"]
    total_pnl = sum(float(t.points_pnl) for t in closed_trades)
    
    # Simple win-rate calculation
    winning_trades = [t for t in closed_trades if float(t.points_pnl) > 0]
    win_rate = (len(winning_trades) / len(closed_trades) * 100.0) if closed_trades else 0.0

    active_count = len([t for t in trades if t.status == "OPEN"])

    # Daily P&L: only trades closed today (UTC)
    today_start = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
    today_trades = [t for t in closed_trades if t.closed_at and t.closed_at >= today_start]
    daily_pnl = sum(float(t.points_pnl) for t in today_trades)
    is_breached = daily_pnl <= -200.0

    return DashboardStats(
        total_points_pnl=total_pnl,
        daily_points_pnl=daily_pnl,
        win_rate=round(win_rate, 2),
        active_trades_count=active_count,
        kill_switch_active=safety_state.kill_switch_active,
        bot_lock_active=safety_state.bot_lock_active,
        is_drawdown_breached=is_breached,
        daily_limit_points=-200.0
    )


@router.post("/kill-switch")
async def toggle_kill_switch(payload: SafetyStateUpdate, db: AsyncSession = Depends(get_db)):
    """Triggers global emergency kill switch, pausing all running bots and closing open trades."""
    safety_state.kill_switch_active = payload.active
    
    if payload.active:
        # 1. Pause all active bots
        stmt = update(Bot).values(status="paused")
        await db.execute(stmt)
        
        # 2. Close all OPEN trades at break-even or slight point slippage
        open_trades_stmt = select(PaperTrade).where(PaperTrade.status == "OPEN")
        result = await db.execute(open_trades_stmt)
        open_trades = [r[0] for r in result]
        
        for trade in open_trades:
            trade.status = "CLOSED"
            trade.exit_price = trade.entry_price
            trade.points_pnl = -0.5  # Simulate slight spread/brokerage fee
            trade.closed_at = datetime.now(timezone.utc)
            db.add(trade)
            
        await db.commit()
        logger.warning("🚨 EMERGENCY HALT - Kill Switch active. Paused all bots and closed trades.")
    
    return {"status": "success", "kill_switch_active": payload.active}


@router.post("/lock")
async def toggle_bot_lock(payload: SafetyStateUpdate):
    """Locks/unlocks bot parameter configuration changes globally."""
    safety_state.bot_lock_active = payload.active
    return {"status": "success", "bot_lock_active": payload.active}


@router.get("/bots/performance", response_model=List[BotPerformance])
async def get_bots_performance(db: AsyncSession = Depends(get_db)):
    """Fetch performance statistics for bots."""
    stmt = select(Bot)
    result = await db.execute(stmt)
    bots = [r[0] for r in result]

    performance = []
    for bot in bots:
        # Fetch trades related to this bot
        trades_stmt = select(PaperTrade).where(PaperTrade.bot_id == bot.id)
        trades_res = await db.execute(trades_stmt)
        bot_trades = [r[0] for r in trades_res]

        closed = [t for t in bot_trades if t.status == "CLOSED"]
        points_pnl = sum(float(t.points_pnl) for t in closed)
        winning = [t for t in closed if float(t.points_pnl) > 0]
        win_rate = (len(winning) / len(closed) * 100.0) if closed else 0.0

        performance.append(
            BotPerformance(
                id=bot.id,
                name=bot.name,
                bot_type=bot.bot_type,
                status=bot.status,
                points_pnl=points_pnl,
                trades_count=len(closed),
                win_rate=round(win_rate, 2),
                risk_violations=0
            )
        )
    return performance


async def _latest_signal_for_request(payload: TriggerTradeRequest, db: AsyncSession) -> tuple[Signal, Asset]:
    if payload.signal_id is not None:
        signal_res = await db.execute(select(Signal).where(Signal.id == payload.signal_id))
        signal = signal_res.scalar_one_or_none()
        if signal is None:
            raise HTTPException(status_code=404, detail=f"Signal {payload.signal_id} not found.")
        asset_res = await db.execute(select(Asset).where(Asset.id == signal.asset_id))
        asset = asset_res.scalar_one_or_none()
        if asset is None:
            raise HTTPException(status_code=404, detail=f"Asset {signal.asset_id} not found.")
        return signal, asset

    stmt = select(Signal, Asset).join(Asset, Signal.asset_id == Asset.id)
    if payload.symbol:
        try:
            record = resolve_to_record(payload.symbol)
        except AssetNotFoundError as exc:
            raise HTTPException(status_code=404, detail=str(exc))
        stmt = stmt.where(Asset.internal_symbol == record["internal_symbol"])

    rows = (
        await db.execute(stmt.order_by(desc(Signal.created_at)).limit(25))
    ).all()
    for signal, asset in rows:
        if normalize_signal(signal.signal) in (SignalValue.BUY.value, SignalValue.SELL.value):
            return signal, asset

    raise HTTPException(status_code=404, detail="No BUY/SELL signal is available for paper trading.")


async def _get_or_create_low_risk_bot(
    *,
    payload: TriggerTradeRequest,
    asset: Asset,
    db: AsyncSession,
) -> Bot:
    if payload.bot_id is not None:
        bot_res = await db.execute(select(Bot).where(Bot.id == payload.bot_id))
        bot = bot_res.scalar_one_or_none()
        if bot is None:
            raise HTTPException(status_code=404, detail=f"Bot {payload.bot_id} not found.")
        return bot

    bot_res = await db.execute(
        select(Bot)
        .where(Bot.asset_id == asset.id, Bot.bot_type == "signal")
        .order_by(desc(Bot.created_at))
        .limit(1)
    )
    bot = bot_res.scalar_one_or_none()
    if bot is not None:
        return bot

    bot = Bot(
        name=f"LOW_RISK Paper Bot - {asset.internal_symbol}",
        bot_type="signal",
        asset_id=asset.id,
        status="paused",
        config={"qty": 1.0},
        safety_settings=get_low_risk_engine().enforce_bot_safety_settings({}),
        current_state={},
    )
    db.add(bot)
    await db.commit()
    await db.refresh(bot)
    return bot


async def _paper_trade_stats(db: AsyncSession) -> tuple[int, int, float]:
    since = datetime.now(timezone.utc) - timedelta(hours=24)
    open_res = await db.execute(select(func.count(PaperTrade.id)).where(PaperTrade.status == "OPEN"))
    daily_res = await db.execute(select(PaperTrade).where(PaperTrade.created_at >= since))
    daily_trades = daily_res.scalars().all()
    open_count = int(open_res.scalar() or 0)
    daily_count = len(daily_trades)
    daily_pnl = sum(float(t.points_pnl) for t in daily_trades if t.status == "CLOSED")
    return open_count, daily_count, daily_pnl


@router.post("/trigger")
async def trigger_paper_trade(
    payload: TriggerTradeRequest | None = None,
    db: AsyncSession = Depends(get_db),
):
    """Create a LOW_RISK paper trade from the latest executable signal."""
    if GLOBAL_SAFETY_STATE["kill_switch_active"]:
        raise HTTPException(status_code=400, detail="Cannot trigger trades: Emergency Kill Switch is active!")

    payload = payload or TriggerTradeRequest()
    signal, asset = await _latest_signal_for_request(payload, db)
    try:
        await assert_live_quality_allowed(db, asset.id)
    except LiveDataQualityError as exc:
        raise HTTPException(status_code=409, detail=exc.detail)

    bot = await _get_or_create_low_risk_bot(payload=payload, asset=asset, db=db)
    open_count, daily_count, daily_pnl = await _paper_trade_stats(db)
    entry_price = payload.current_price
    if entry_price is None:
        entry_price = float(signal.entry_price) if signal.entry_price is not None else None

    decision = get_low_risk_engine().evaluate_signal(
        signal=signal.signal,
        action_class=signal.action_class,
        entry_price=entry_price,
        stop_loss=float(signal.stop_loss) if signal.stop_loss is not None else None,
        target_1=float(signal.target_1) if signal.target_1 is not None else None,
        open_trades_count=open_count,
        daily_orders_count=daily_count,
        daily_points_pnl=daily_pnl,
    )
    if not decision.allowed:
        raise HTTPException(
            status_code=409,
            detail={
                "message": decision.reason,
                "risk_profile": decision.profile,
                "violations": decision.violations,
                "planned_loss_points": decision.planned_loss_points,
                "rrr": decision.rrr,
            },
        )

    direction = normalize_signal(signal.signal)
    
    trade = PaperTrade(
        bot_id=bot.id,
        asset_id=asset.id,
        direction=direction,
        entry_price=entry_price,
        exit_price=None,
        points_pnl=0.0,
        reasoning=signal.trigger_reason or signal.explanation or "LOW_RISK signal-backed paper trade.",
        status="OPEN",
        risk_profile=LOW_RISK,
        created_at=datetime.now(timezone.utc),
        closed_at=None,
    )
    db.add(trade)
    
    log = BotLog(
        bot_id=bot.id,
        log_type="order_placed",
        message=f"Opened LOW_RISK paper trade from signal {signal.id}: {direction} {asset.internal_symbol}",
        payload={"signal_id": signal.id, "risk_profile": LOW_RISK, "rrr": decision.rrr},
        created_at=datetime.now(timezone.utc)
    )
    db.add(log)
    
    await db.commit()
    await db.refresh(trade)
    return {
        "status": "success",
        "trade_id": trade.id,
        "signal_id": signal.id,
        "symbol": asset.internal_symbol,
        "direction": direction,
        "risk_profile": LOW_RISK,
        "planned_loss_points": decision.planned_loss_points,
        "rrr": decision.rrr,
    }



@router.post("/sim-trigger")
async def trigger_simulated_trade(db: AsyncSession = Depends(get_db)):
    """Compatibility wrapper: now opens a LOW_RISK signal-backed paper trade.
    Falls back to a dummy trade if no signals are available.
    """
    try:
        try:
            return await trigger_paper_trade(TriggerTradeRequest(), db)
        except HTTPException as exc:
            if exc.status_code == 404 and "No BUY/SELL signal" in str(exc.detail):
                # Fallback to dummy trade
                # Find any asset
                stmt = select(Asset).limit(1)
                result = await db.execute(stmt)
                asset = result.scalar_one_or_none()
                
                if not asset:
                    raise HTTPException(status_code=404, detail="No assets available to simulate trade.")
                    
                bot = await _get_or_create_low_risk_bot(payload=TriggerTradeRequest(), asset=asset, db=db)
                
                trade = PaperTrade(
                    bot_id=bot.id,
                    asset_id=asset.id,
                    direction="BUY",
                    entry_price=100.0, # Dummy price
                    exit_price=None,
                    points_pnl=0.0,
                    reasoning="Simulated trade (Fallback: No active signals found).",
                    status="OPEN",
                    risk_profile="LOW_RISK",
                    created_at=datetime.now(timezone.utc),
                    closed_at=None,
                )
                db.add(trade)
                
                log = BotLog(
                    bot_id=bot.id,
                    log_type="order_placed",
                    message=f"Opened Simulated paper trade (Fallback): BUY {asset.internal_symbol}",
                    payload={"risk_profile": "LOW_RISK"},
                    created_at=datetime.now(timezone.utc)
                )
                db.add(log)
                
                await db.commit()
                await db.refresh(trade)
                
                return {
                    "status": "success",
                    "trade_id": trade.id,
                    "symbol": asset.internal_symbol,
                    "direction": "BUY",
                    "risk_profile": "LOW_RISK",
                }
            else:
                raise exc
    except HTTPException as exc:
        raise exc
    except Exception as exc:
        logger.exception("Unhandled error in trigger_simulated_trade: %s", exc)
        raise HTTPException(status_code=500, detail=f"Unhandled error: {exc}")


# ── Auto-Bot Control Endpoints ────────────────────────────────────────────────

@router.get("/auto-bot/status")
async def get_auto_bot_status():
    """Get the current auto-bot running status."""
    from services.worker.tasks.auto_trader import AUTO_BOT_STATE
    return {
        "enabled": AUTO_BOT_STATE["enabled"],
        "last_scan_at": AUTO_BOT_STATE["last_scan_at"],
        "trades_placed_today": AUTO_BOT_STATE["trades_placed_today"],
        "trades_closed_today": AUTO_BOT_STATE["trades_closed_today"],
        "last_scan_result": AUTO_BOT_STATE["last_scan_result"],
    }


@router.post("/auto-bot/toggle")
async def toggle_auto_bot(payload: SafetyStateUpdate):
    """Enable or disable the auto paper trading bot."""
    from services.worker.tasks.auto_trader import AUTO_BOT_STATE
    AUTO_BOT_STATE["enabled"] = payload.active
    if not payload.active:
        # Reset daily counters on disable
        AUTO_BOT_STATE["trades_placed_today"] = 0
        AUTO_BOT_STATE["trades_closed_today"] = 0
    logger.info("Auto-bot %s", "ENABLED" if payload.active else "DISABLED")
    return {"status": "success", "enabled": payload.active}


@router.get("/auto-bot/rules")
async def get_auto_bot_rules():
    """List all active auto-bot trading rules (default + custom)."""
    from services.worker.tasks.auto_trader import DEFAULT_RULES, CUSTOM_RULES
    return {
        "default_rules": DEFAULT_RULES,
        "custom_rules": CUSTOM_RULES,
    }


class CustomRuleRequest(BaseModel):
    name: str = Field(..., min_length=3, max_length=100)
    description: str = Field("", max_length=500)
    condition: str = Field(
        ...,
        description="Rule condition template, e.g. 'RSI < 30 AND MACD_CROSS = BULL'",
    )
    action: str = Field("BUY", description="BUY or SELL")
    enabled: bool = True


@router.post("/auto-bot/rules")
async def add_custom_rule(rule: CustomRuleRequest):
    """Add a user-defined custom trading rule for the auto-bot."""
    from services.worker.tasks.auto_trader import CUSTOM_RULES
    import uuid
    new_rule = {
        "id": f"custom_{uuid.uuid4().hex[:8]}",
        "name": rule.name,
        "description": rule.description,
        "condition": rule.condition,
        "action": rule.action,
        "enabled": rule.enabled,
        "type": "custom",
    }
    CUSTOM_RULES.append(new_rule)
    logger.info("Custom auto-bot rule added: %s", new_rule["name"])
    return {"status": "success", "rule": new_rule}
