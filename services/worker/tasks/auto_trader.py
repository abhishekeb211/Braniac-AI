"""
Auto Paper Trading Bot — Celery periodic task.

Scans all active assets for latest BUY/SELL signals every 5 minutes
and auto-places/closes paper trades through the LOW_RISK engine.

Schedule: registered in celery_app.py as beat periodic tasks.
"""

from __future__ import annotations

import logging
from datetime import datetime, timezone, timedelta

from celery import shared_task

logger = logging.getLogger(__name__)

# In-memory auto-bot state (mirrors the paper_trades GLOBAL_SAFETY_STATE pattern)
AUTO_BOT_STATE = {
    "enabled": False,
    "last_scan_at": None,
    "trades_placed_today": 0,
    "trades_closed_today": 0,
    "last_scan_result": None,
}

# Default bot rules (user can override via API)
DEFAULT_RULES = [
    {
        "id": "rule_signal_follow",
        "name": "Follow BUY/SELL Signals",
        "description": "Open paper trade when a BUY or SELL signal is emitted by the decision agent",
        "enabled": True,
        "type": "signal_follow",
    },
    {
        "id": "rule_stop_loss_exit",
        "name": "Stop Loss Auto-Close",
        "description": "Close open trade when current price breaches the stop loss level",
        "enabled": True,
        "type": "stop_loss",
    },
    {
        "id": "rule_target_exit",
        "name": "Target Profit Auto-Close",
        "description": "Close open trade when current price reaches target_1 level",
        "enabled": True,
        "type": "target_hit",
    },
    {
        "id": "rule_signal_reversal",
        "name": "Signal Reversal Close",
        "description": "Close open BUY trade if a SELL signal is emitted (and vice versa)",
        "enabled": True,
        "type": "signal_reversal",
    },
]

# User-defined custom rules (populated via API)
CUSTOM_RULES: list[dict] = []


@shared_task(name="auto_trade_scan", bind=True, max_retries=1)
def auto_trade_scan(self):
    """
    Main periodic scan task.
    Evaluates all active assets for executable signals and opens paper trades.
    """
    if not AUTO_BOT_STATE["enabled"]:
        logger.debug("Auto-bot is disabled, skipping scan.")
        return {"status": "skipped", "reason": "disabled"}

    import asyncio
    loop = asyncio.new_event_loop()
    try:
        result = loop.run_until_complete(_async_scan_and_trade())
        AUTO_BOT_STATE["last_scan_at"] = datetime.now(timezone.utc).isoformat()
        AUTO_BOT_STATE["last_scan_result"] = result
        return result
    except Exception as exc:
        logger.exception("Auto-trade scan failed: %s", exc)
        return {"status": "error", "error": str(exc)}
    finally:
        loop.close()


@shared_task(name="auto_trade_close_check", bind=True, max_retries=1)
def auto_trade_close_check(self):
    """
    Periodic check for open trades that should be closed
    (stop loss hit, target reached, signal reversal).
    """
    if not AUTO_BOT_STATE["enabled"]:
        return {"status": "skipped", "reason": "disabled"}

    import asyncio
    loop = asyncio.new_event_loop()
    try:
        result = loop.run_until_complete(_async_check_and_close())
        return result
    except Exception as exc:
        logger.exception("Auto-trade close check failed: %s", exc)
        return {"status": "error", "error": str(exc)}
    finally:
        loop.close()


async def _async_scan_and_trade():
    """Scan active assets for signals and open paper trades."""
    from sqlalchemy import select, desc
    from market_ai.db.session import async_session_factory
    from market_ai.db.models import Asset, Signal, PaperTrade, Bot, BotLog
    from market_ai.signals.contract import SignalValue, normalize_signal
    from market_ai.risk.profile_engine import LOW_RISK, get_low_risk_engine

    async with async_session_factory() as db:
        # Get all active assets
        assets_result = await db.execute(
            select(Asset).where(Asset.active.is_(True))
        )
        assets = assets_result.scalars().all()

        scanned = 0
        trades_opened = 0
        skipped = 0

        for asset in assets:
            scanned += 1

            # Get latest signal for this asset
            signal_result = await db.execute(
                select(Signal)
                .where(Signal.asset_id == asset.id)
                .order_by(desc(Signal.created_at))
                .limit(1)
            )
            signal = signal_result.scalar_one_or_none()
            if signal is None:
                continue

            direction = normalize_signal(signal.signal)
            if direction not in (SignalValue.BUY.value, SignalValue.SELL.value):
                continue

            # Check if we already have an open trade for this asset
            open_trade_result = await db.execute(
                select(PaperTrade)
                .where(PaperTrade.asset_id == asset.id, PaperTrade.status == "OPEN")
            )
            if open_trade_result.scalar_one_or_none() is not None:
                skipped += 1
                continue

            # Check risk rules
            engine = get_low_risk_engine()
            entry_price = float(signal.entry_price) if signal.entry_price else None
            if entry_price is None:
                continue

            # Get or create bot
            bot_result = await db.execute(
                select(Bot)
                .where(Bot.asset_id == asset.id, Bot.bot_type == "signal")
                .order_by(desc(Bot.created_at))
                .limit(1)
            )
            bot = bot_result.scalar_one_or_none()
            if bot is None:
                bot = Bot(
                    name=f"AUTO Paper Bot - {asset.internal_symbol}",
                    bot_type="signal",
                    asset_id=asset.id,
                    status="active",
                    config={"qty": 1.0, "auto": True},
                    safety_settings=engine.enforce_bot_safety_settings({}),
                    current_state={},
                )
                db.add(bot)
                await db.commit()
                await db.refresh(bot)

            # Open the trade
            trade = PaperTrade(
                bot_id=bot.id,
                asset_id=asset.id,
                direction=direction,
                entry_price=entry_price,
                exit_price=None,
                points_pnl=0.0,
                reasoning=f"AUTO-BOT: {signal.trigger_reason or signal.explanation or 'Signal-based auto trade'}",
                status="OPEN",
                risk_profile=LOW_RISK,
                created_at=datetime.now(timezone.utc),
                closed_at=None,
            )
            db.add(trade)

            log = BotLog(
                bot_id=bot.id,
                log_type="auto_trade_open",
                message=f"Auto-bot opened {direction} paper trade for {asset.internal_symbol} at {entry_price}",
                payload={"signal_id": signal.id, "entry_price": entry_price},
                created_at=datetime.now(timezone.utc),
            )
            db.add(log)

            trades_opened += 1
            AUTO_BOT_STATE["trades_placed_today"] += 1

        await db.commit()

    return {
        "status": "completed",
        "scanned": scanned,
        "trades_opened": trades_opened,
        "skipped_existing": skipped,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


async def _async_check_and_close():
    """Check open trades for exit conditions and close them."""
    from sqlalchemy import select, desc
    from market_ai.db.session import async_session_factory
    from market_ai.db.models import Asset, Signal, PaperTrade, OhlcvBar, BotLog
    from market_ai.signals.contract import SignalValue, normalize_signal

    async with async_session_factory() as db:
        # Get all open trades
        open_result = await db.execute(
            select(PaperTrade, Asset)
            .join(Asset, PaperTrade.asset_id == Asset.id)
            .where(PaperTrade.status == "OPEN")
        )
        trades = open_result.all()

        closed_count = 0

        for trade, asset in trades:
            # Get latest price from OHLCV
            bar_result = await db.execute(
                select(OhlcvBar)
                .where(OhlcvBar.asset_id == asset.id, OhlcvBar.interval == "1d")
                .order_by(OhlcvBar.time.desc())
                .limit(1)
            )
            latest_bar = bar_result.scalar_one_or_none()
            if latest_bar is None:
                continue

            current_price = float(latest_bar.close)
            entry_price = float(trade.entry_price)
            close_reason = None
            exit_price = current_price

            # Check for signal reversal
            signal_result = await db.execute(
                select(Signal)
                .where(Signal.asset_id == asset.id)
                .order_by(desc(Signal.created_at))
                .limit(1)
            )
            latest_signal = signal_result.scalar_one_or_none()
            if latest_signal:
                sig_dir = normalize_signal(latest_signal.signal)
                if trade.direction == SignalValue.BUY.value and sig_dir == SignalValue.SELL.value:
                    close_reason = "Signal reversal: BUY → SELL"
                elif trade.direction == SignalValue.SELL.value and sig_dir == SignalValue.BUY.value:
                    close_reason = "Signal reversal: SELL → BUY"

            # Check stop loss (simplified: 3% from entry for BUY, inverse for SELL)
            if close_reason is None:
                if trade.direction == SignalValue.BUY.value and current_price < entry_price * 0.97:
                    close_reason = f"Stop loss triggered: price {current_price:.2f} < {entry_price * 0.97:.2f}"
                elif trade.direction == SignalValue.SELL.value and current_price > entry_price * 1.03:
                    close_reason = f"Stop loss triggered: price {current_price:.2f} > {entry_price * 1.03:.2f}"

            # Check target hit (simplified: 5% from entry)
            if close_reason is None:
                if trade.direction == SignalValue.BUY.value and current_price >= entry_price * 1.05:
                    close_reason = f"Target hit: price {current_price:.2f} >= {entry_price * 1.05:.2f}"
                elif trade.direction == SignalValue.SELL.value and current_price <= entry_price * 0.95:
                    close_reason = f"Target hit: price {current_price:.2f} <= {entry_price * 0.95:.2f}"

            if close_reason:
                # Calculate P&L
                if trade.direction == SignalValue.BUY.value:
                    pnl = exit_price - entry_price
                else:
                    pnl = entry_price - exit_price

                trade.exit_price = exit_price
                trade.points_pnl = round(pnl, 4)
                trade.status = "CLOSED"
                trade.closed_at = datetime.now(timezone.utc)
                trade.reasoning = f"{trade.reasoning} | CLOSED: {close_reason}"
                db.add(trade)

                log = BotLog(
                    bot_id=trade.bot_id,
                    log_type="auto_trade_close",
                    message=f"Auto-bot closed trade #{trade.id}: {close_reason} (P&L: {pnl:+.2f})",
                    payload={"trade_id": trade.id, "pnl": pnl, "reason": close_reason},
                    created_at=datetime.now(timezone.utc),
                )
                db.add(log)
                closed_count += 1
                AUTO_BOT_STATE["trades_closed_today"] += 1

        await db.commit()

    return {
        "status": "completed",
        "trades_closed": closed_count,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }
