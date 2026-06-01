"""
Bot Engine for executing and managing trading bots with safety gates.
"""

from __future__ import annotations

import logging
from datetime import datetime, timezone, date
from decimal import Decimal
from typing import Any, Dict, List, Optional
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from market_ai.db.models import Bot, BotLog, Asset, OhlcvBar, Signal
from market_ai.data.quality.live_gate import assert_live_quality_allowed
from market_ai.risk.profile_engine import get_low_risk_engine
from market_ai.signals.contract import ActionClass, SignalValue, normalize_action_class, normalize_signal

logger = logging.getLogger(__name__)


class BotSafetyViolation(Exception):
    """Exception raised when a safety limit is breached."""
    pass


class BotEngine:
    """
    Engine to manage and execute bot logic (Grid, DCA, Signal, etc.)
    with safety gates and risk controls.
    """

    @staticmethod
    async def create_log(
        db: AsyncSession,
        log_type: str,
        message: str,
        bot_id: Optional[int] = None,
        rule_id: Optional[int] = None,
        payload: Optional[Dict[str, Any]] = None,
    ) -> BotLog:
        """Helper to write bot/automation execution log to the database."""
        log_entry = BotLog(
            bot_id=bot_id,
            rule_id=rule_id,
            log_type=log_type,
            message=message,
            payload=payload or {},
        )
        db.add(log_entry)
        await db.commit()

        # Stream event over WebSocket if connection manager is loaded
        try:
            from services.api.routers.automation import manager
            import asyncio
            asyncio.create_task(manager.broadcast({
                "event": "bot_log",
                "bot_id": bot_id,
                "rule_id": rule_id,
                "log_type": log_type,
                "message": message,
                "payload": payload or {},
                "created_at": datetime.now(timezone.utc).isoformat()
            }))
        except (ImportError, Exception):
            pass

        return log_entry


    @classmethod
    async def run_step(cls, db: AsyncSession, bot_id: int, current_price: float) -> Dict[str, Any]:
        """
        Executes a single step for a given bot.
        Evaluates current market price, applies bot-specific logic,
        runs safety controls, and records logs.
        """
        # 1. Load Bot details
        stmt = select(Bot).where(Bot.id == bot_id)
        res = await db.execute(stmt)
        bot = res.scalar_one_or_none()
        if not bot:
            raise ValueError(f"Bot with ID {bot_id} not found.")

        if bot.status != "running":
            return {"status": "skipped", "reason": f"Bot is in {bot.status} state."}

        await assert_live_quality_allowed(db, bot.asset_id)

        # 2. Check and initialize state
        state = bot.current_state or {}
        if not state:
            state = {
                "positions_qty": 0.0,
                "average_entry": 0.0,
                "total_loss_today": 0.0,
                "orders_count_today": 0,
                "last_order_date": None,
                "pnl": 0.0,
                "history": []
            }

        # Reset daily limits if new day
        today_str = date.today().isoformat()
        if state.get("last_order_date") != today_str:
            state["orders_count_today"] = 0
            state["total_loss_today"] = 0.0
            state["last_order_date"] = today_str

        # 3. Apply Safety Controls
        safety = get_low_risk_engine().enforce_bot_safety_settings(bot.safety_settings or {})
        bot.safety_settings = safety
        daily_order_limit = safety.get("daily_order_limit", 50)
        max_loss_limit = safety.get("max_loss_limit", 1000.0)
        max_position_size = safety.get("max_position_size", 100.0)

        # A. Max Loss Limit Check
        if state["total_loss_today"] >= max_loss_limit:
            bot.status = "error"
            bot.current_state = state
            await db.commit()
            await cls.create_log(
                db,
                "safety_trigger",
                f"Bot paused due to daily loss limit hit: {state['total_loss_today']} >= {max_loss_limit}",
                bot_id=bot.id,
                payload={"total_loss_today": state["total_loss_today"], "max_loss_limit": max_loss_limit}
            )
            return {"status": "error", "reason": "Daily loss limit exceeded."}

        # 4. Process bot type specific logic
        result_action = None
        bot_type = bot.bot_type.lower()
        config = bot.config or {}

        if bot_type == "dca":
            result_action = await cls._execute_dca_logic(db, bot, state, config, current_price, daily_order_limit)
        elif bot_type == "grid":
            result_action = await cls._execute_grid_logic(db, bot, state, config, current_price, daily_order_limit, max_position_size)
        elif bot_type == "signal":
            result_action = await cls._execute_signal_logic(db, bot, state, config, current_price, daily_order_limit, max_position_size)
        elif bot_type == "alert_to_order":
            result_action = await cls._execute_alert_to_order_logic(db, bot, state, config, current_price, daily_order_limit, max_position_size)
        elif bot_type == "rebalancing":
            result_action = await cls._execute_rebalancing_logic(db, bot, state, config, current_price, daily_order_limit)
        elif bot_type == "trailing_stop":
            result_action = await cls._execute_trailing_stop_logic(db, bot, state, config, current_price)
        else:
            result_action = {"action": "error", "reason": f"Unsupported bot type '{bot_type}'. Supported: dca, grid, signal, alert_to_order, rebalancing, trailing_stop."}

        # 5. Commit state updates
        bot.current_state = state
        await db.commit()

        return {
            "bot_id": bot.id,
            "bot_name": bot.name,
            "bot_type": bot.bot_type,
            "status": bot.status,
            "execution_result": result_action,
            "state": state
        }

    @classmethod
    async def _execute_dca_logic(
        cls,
        db: AsyncSession,
        bot: Bot,
        state: Dict[str, Any],
        config: Dict[str, Any],
        current_price: float,
        daily_order_limit: int,
    ) -> Dict[str, Any]:
        """DCA Bot: periodically buys a fixed quantity or monetary value."""
        dca_interval = config.get("interval", "daily") # e.g., "daily"
        buy_qty = config.get("qty", 1.0)
        buy_amount = config.get("amount", 100.0)
        use_amount = config.get("use_amount", False)

        # Check last purchase time in state
        last_buy = state.get("last_buy_timestamp")
        now_ts = datetime.now(timezone.utc).timestamp()
        
        # In this simulation, we check if 24 hours (or whatever interval) have elapsed,
        # or for simple testing/execution we can trigger on a condition.
        should_buy = False
        if not last_buy:
            should_buy = True
        else:
            elapsed = now_ts - last_buy
            interval_secs = 86400 if dca_interval == "daily" else 3600
            if elapsed >= interval_secs:
                should_buy = True

        if should_buy:
            # Check daily order limit
            if state["orders_count_today"] >= daily_order_limit:
                await cls.create_log(
                    db,
                    "warning",
                    f"DCA order skipped: daily order limit of {daily_order_limit} reached.",
                    bot_id=bot.id
                )
                return {"action": "skip", "reason": "Daily order limit reached."}

            # Place Order
            qty_to_buy = (buy_amount / current_price) if use_amount else buy_qty
            cost = qty_to_buy * current_price
            
            # Update position
            old_qty = state["positions_qty"]
            old_entry = state["average_entry"]
            new_qty = old_qty + qty_to_buy
            new_entry = ((old_entry * old_qty) + cost) / new_qty if new_qty > 0 else 0.0

            state["positions_qty"] = new_qty
            state["average_entry"] = new_entry
            state["orders_count_today"] += 1
            state["last_buy_timestamp"] = now_ts
            
            await cls.create_log(
                db,
                "order_placed",
                f"DCA bought {qty_to_buy:.4f} units at {current_price:.2f} (Cost: {cost:.2f})",
                bot_id=bot.id,
                payload={"qty": qty_to_buy, "price": current_price, "cost": cost}
            )
            return {"action": "buy", "qty": qty_to_buy, "price": current_price}

        return {"action": "hold", "reason": "Interval has not elapsed yet."}

    @classmethod
    async def _execute_grid_logic(
        cls,
        db: AsyncSession,
        bot: Bot,
        state: Dict[str, Any],
        config: Dict[str, Any],
        current_price: float,
        daily_order_limit: int,
        max_position_size: float,
    ) -> Dict[str, Any]:
        """Grid Bot: buys below and sells above reference price in intervals."""
        upper_price = config.get("upper_price", 150.0)
        lower_price = config.get("lower_price", 100.0)
        grid_levels_count = config.get("grid_levels", 10)
        qty_per_level = config.get("qty_per_level", 1.0)

        # Generate grid levels if not present
        if "levels" not in state:
            price_step = (upper_price - lower_price) / (grid_levels_count - 1)
            levels = [lower_price + (i * price_step) for i in range(grid_levels_count)]
            # levels will track state: "idle" | "buy_placed" | "sell_placed"
            state["levels"] = [{"price": p, "status": "idle"} for p in levels]
            state["last_grid_price"] = current_price
            await cls.create_log(
                db,
                "info",
                f"Initialized Grid Bot with {grid_levels_count} levels from {lower_price} to {upper_price}.",
                bot_id=bot.id,
                payload={"levels": levels}
            )

        last_price = state.get("last_grid_price", current_price)
        state["last_grid_price"] = current_price

        # Check order limit
        if state["orders_count_today"] >= daily_order_limit:
            return {"action": "skip", "reason": "Daily order limit reached."}

        action_taken = {"action": "hold", "reason": "No grid levels crossed."}

        # Check levels crossed
        for lvl in state["levels"]:
            lvl_price = lvl["price"]
            
            # 1. Price fell below level -> Buy Opportunity
            if last_price > lvl_price >= current_price and lvl["status"] != "buy_placed":
                if state["positions_qty"] + qty_per_level > max_position_size:
                    await cls.create_log(
                        db,
                        "warning",
                        f"Grid Buy skipped: Exceeds max position size of {max_position_size}.",
                        bot_id=bot.id
                    )
                    continue

                # Execute buy order simulation
                cost = qty_per_level * current_price
                old_qty = state["positions_qty"]
                old_entry = state["average_entry"]
                new_qty = old_qty + qty_per_level
                new_entry = ((old_entry * old_qty) + cost) / new_qty if new_qty > 0 else 0.0

                state["positions_qty"] = new_qty
                state["average_entry"] = new_entry
                state["orders_count_today"] += 1
                lvl["status"] = "buy_placed"

                await cls.create_log(
                    db,
                    "order_placed",
                    f"Grid buy triggered at {current_price:.2f} (Level: {lvl_price:.2f})",
                    bot_id=bot.id,
                    payload={"qty": qty_per_level, "price": current_price, "level": lvl_price}
                )
                action_taken = {"action": "buy", "qty": qty_per_level, "price": current_price, "level": lvl_price}
                break # Limit to 1 trigger per tick

            # 2. Price rose above level -> Sell Opportunity
            elif last_price < lvl_price <= current_price and lvl["status"] == "buy_placed":
                # Execute sell order simulation (take profit)
                proceeds = qty_per_level * current_price
                old_qty = state["positions_qty"]
                old_entry = state["average_entry"]
                
                if old_qty >= qty_per_level:
                    profit = (current_price - old_entry) * qty_per_level
                    new_qty = old_qty - qty_per_level
                    state["positions_qty"] = new_qty
                    state["pnl"] += profit
                    state["orders_count_today"] += 1
                    lvl["status"] = "idle" # Reset grid level

                    await cls.create_log(
                        db,
                        "order_placed",
                        f"Grid sell triggered at {current_price:.2f} (Level: {lvl_price:.2f}, Profit: {profit:.2f})",
                        bot_id=bot.id,
                        payload={"qty": qty_per_level, "price": current_price, "level": lvl_price, "profit": profit}
                    )
                    action_taken = {"action": "sell", "qty": qty_per_level, "price": current_price, "level": lvl_price}
                    break

        return action_taken

    @classmethod
    async def _execute_signal_logic(
        cls,
        db: AsyncSession,
        bot: Bot,
        state: Dict[str, Any],
        config: Dict[str, Any],
        current_price: float,
        daily_order_limit: int,
        max_position_size: float,
    ) -> Dict[str, Any]:
        """Signal Bot: executes orders based on research signals in database."""
        # Fetch latest signal for this asset
        stmt = (
            select(Signal)
            .where(Signal.asset_id == bot.asset_id)
            .order_by(Signal.created_at.desc())
            .limit(1)
        )
        res = await db.execute(stmt)
        latest_signal = res.scalar_one_or_none()

        if not latest_signal:
            return {"action": "hold", "reason": "No signals available for this asset."}

        # Avoid executing stale signals
        now = datetime.now(timezone.utc)
        sig_age = (now - latest_signal.created_at).total_seconds()
        if sig_age > 86400: # Stale signal (>24h)
            return {"action": "hold", "reason": f"Latest signal {latest_signal.signal} is stale ({sig_age/3600:.1f} hours old)."}

        # Position management
        pos_qty = state["positions_qty"]
        target_qty = config.get("qty", 10.0)

        # Check order limit
        if state["orders_count_today"] >= daily_order_limit:
            return {"action": "skip", "reason": "Daily order limit reached."}

        latest_signal_value = normalize_signal(latest_signal.signal)
        latest_action_class = normalize_action_class(latest_signal.action_class)

        if latest_signal_value == SignalValue.BUY.value and pos_qty == 0:
            decision = get_low_risk_engine().evaluate_signal(
                signal=latest_signal_value,
                action_class=latest_action_class,
                entry_price=float(latest_signal.entry_price) if latest_signal.entry_price is not None else current_price,
                stop_loss=float(latest_signal.stop_loss) if latest_signal.stop_loss is not None else None,
                target_1=float(latest_signal.target_1) if latest_signal.target_1 is not None else None,
                open_trades_count=1 if pos_qty else 0,
                daily_orders_count=state["orders_count_today"],
                daily_points_pnl=float(state.get("pnl", 0.0)),
            )
            if not decision.allowed:
                await cls.create_log(
                    db,
                    "safety_trigger",
                    decision.reason,
                    bot_id=bot.id,
                    payload={"signal_id": latest_signal.id, "violations": decision.violations},
                )
                return {"action": "skip", "reason": decision.reason}

            # Place buy order
            if target_qty > max_position_size:
                return {"action": "skip", "reason": f"Target quantity {target_qty} exceeds max position size."}

            state["positions_qty"] = target_qty
            state["average_entry"] = current_price
            state["orders_count_today"] += 1
            
            await cls.create_log(
                db,
                "order_placed",
                f"Signal bot bought {target_qty} units at {current_price:.2f} based on BUY signal.",
                bot_id=bot.id,
                payload={"qty": target_qty, "price": current_price, "signal_id": latest_signal.id}
            )
            return {"action": "buy", "qty": target_qty, "price": current_price}

        elif latest_signal_value in (SignalValue.SELL.value, SignalValue.AVOID.value) and pos_qty > 0:
            # Place sell order (exit position)
            profit = (current_price - state["average_entry"]) * pos_qty
            state["positions_qty"] = 0.0
            state["average_entry"] = 0.0
            state["pnl"] += profit
            state["orders_count_today"] += 1
            
            await cls.create_log(
                db,
                "order_placed",
                f"Signal bot sold {pos_qty} units at {current_price:.2f} based on {latest_signal.signal} signal (Profit: {profit:.2f}).",
                bot_id=bot.id,
                payload={"qty": pos_qty, "price": current_price, "profit": profit, "signal_id": latest_signal.id}
            )
            return {"action": "sell", "qty": pos_qty, "price": current_price}

        return {"action": "hold", "reason": f"Signal is {latest_signal_value}, current position qty is {pos_qty}."}

    @classmethod
    async def _execute_alert_to_order_logic(
        cls,
        db: AsyncSession,
        bot: Bot,
        state: Dict[str, Any],
        config: Dict[str, Any],
        current_price: float,
        daily_order_limit: int,
        max_position_size: float,
    ) -> Dict[str, Any]:
        """
        Alert-to-Order Bot: converts an active AutomationRule alert into a paper order.

        Required config keys:
          rule_id (int, optional)        — ID of the AutomationRule to monitor; if omitted,
                                           falls back to inline threshold config.
          alert_threshold_price (float)  — price level that triggers the order (inline mode).
          alert_direction (str)          — "above" | "below" (inline mode).
          order_side (str)               — "BUY" | "SELL".
          qty (float)                    — quantity to trade.
        """
        if state["orders_count_today"] >= daily_order_limit:
            return {"action": "skip", "reason": "Daily order limit reached."}

        order_side = config.get("order_side", "BUY").upper()
        qty = float(config.get("qty", 1.0))
        rule_id = config.get("rule_id")

        triggered = False
        trigger_reason = ""

        if rule_id:
            # Evaluate the referenced AutomationRule's price_cross trigger directly
            from market_ai.db.models import AutomationRule
            stmt = select(AutomationRule).where(
                AutomationRule.id == rule_id,
                AutomationRule.asset_id == bot.asset_id,
                AutomationRule.is_active.is_(True),
            )
            res = await db.execute(stmt)
            rule = res.scalar_one_or_none()

            if rule is None:
                return {"action": "hold", "reason": f"AutomationRule {rule_id} not found or inactive."}

            trigger_cfg = rule.trigger_config or {}
            if rule.trigger_type == "price_cross":
                threshold = float(trigger_cfg.get("value", 0.0))
                direction = trigger_cfg.get("direction", "above")
                last_price = float(state.get("last_checked_price", current_price))
                if direction == "above" and last_price < threshold <= current_price:
                    triggered = True
                elif direction == "below" and last_price > threshold >= current_price:
                    triggered = True
                if triggered:
                    trigger_reason = f"AutomationRule {rule_id} price_cross {direction} {threshold}"
                    # Use order params from rule's action_config if available
                    action_cfg = rule.action_config or {}
                    order_side = action_cfg.get("side", order_side).upper()
                    qty = float(action_cfg.get("qty", qty))
        else:
            # Inline threshold mode
            threshold = float(config.get("alert_threshold_price", 0.0))
            direction = config.get("alert_direction", "above").lower()
            last_price = float(state.get("last_checked_price", current_price))
            if direction == "above" and last_price < threshold <= current_price:
                triggered = True
            elif direction == "below" and last_price > threshold >= current_price:
                triggered = True
            if triggered:
                trigger_reason = f"inline price_cross {direction} {threshold}"

        state["last_checked_price"] = current_price

        if not triggered:
            return {"action": "hold", "reason": "Alert threshold not crossed."}

        # Prevent re-triggering until price moves away and back
        last_trigger_price = state.get("last_trigger_price")
        if last_trigger_price is not None and abs(current_price - last_trigger_price) < 0.01 * current_price:
            return {"action": "hold", "reason": "Price has not moved sufficiently since last trigger."}

        # Safety checks
        if order_side == "BUY" and state["positions_qty"] + qty > max_position_size:
            return {"action": "skip", "reason": f"Buy would exceed max position size ({max_position_size})."}
        if order_side == "SELL" and state["positions_qty"] < qty:
            return {"action": "skip", "reason": "Insufficient position to sell."}

        # Execute the order
        if order_side == "BUY":
            cost = qty * current_price
            old_qty = state["positions_qty"]
            old_entry = state["average_entry"]
            new_qty = old_qty + qty
            new_entry = ((old_entry * old_qty) + cost) / new_qty if new_qty > 0 else current_price
            state["positions_qty"] = new_qty
            state["average_entry"] = new_entry
        else:
            profit = (current_price - state["average_entry"]) * qty
            state["positions_qty"] = max(0.0, state["positions_qty"] - qty)
            state["pnl"] = state.get("pnl", 0.0) + profit
            if state["positions_qty"] == 0:
                state["average_entry"] = 0.0

        state["orders_count_today"] += 1
        state["last_trigger_price"] = current_price

        await cls.create_log(
            db,
            "order_placed",
            f"Alert-to-Order {order_side} {qty} units at {current_price:.2f} (trigger: {trigger_reason})",
            bot_id=bot.id,
            payload={"side": order_side, "qty": qty, "price": current_price, "trigger": trigger_reason},
        )
        return {"action": order_side.lower(), "qty": qty, "price": current_price, "trigger": trigger_reason}

    @classmethod
    async def _execute_rebalancing_logic(
        cls,
        db: AsyncSession,
        bot: Bot,
        state: Dict[str, Any],
        config: Dict[str, Any],
        current_price: float,
        daily_order_limit: int,
    ) -> Dict[str, Any]:
        """
        Rebalancing Bot: periodically adjusts the position to hit a target allocation.

        Required config keys:
          target_allocation_pct (float)  — desired % of portfolio_value_est in this asset (0–100).
          portfolio_value_est (float)    — estimated total portfolio value in currency units.
          rebalance_threshold_pct (float)— minimum deviation (%) before rebalancing fires (default 5.0).
        """
        if state["orders_count_today"] >= daily_order_limit:
            return {"action": "skip", "reason": "Daily order limit reached."}

        target_pct = float(config.get("target_allocation_pct", 10.0)) / 100.0
        portfolio_value = float(config.get("portfolio_value_est", 0.0))
        threshold_pct = float(config.get("rebalance_threshold_pct", 5.0)) / 100.0

        if portfolio_value <= 0:
            return {"action": "hold", "reason": "portfolio_value_est must be > 0 in bot config."}

        current_qty = float(state.get("positions_qty", 0.0))
        current_value = current_qty * current_price
        current_pct = current_value / portfolio_value
        deviation = current_pct - target_pct

        if abs(deviation) < threshold_pct:
            return {
                "action": "hold",
                "reason": (
                    f"Allocation deviation {deviation * 100:.2f}% is within threshold "
                    f"±{threshold_pct * 100:.1f}%. No rebalance needed."
                ),
            }

        target_value = portfolio_value * target_pct
        target_qty = target_value / current_price
        delta_qty = target_qty - current_qty

        if abs(delta_qty) < 1e-6:
            return {"action": "hold", "reason": "Delta quantity negligible after rounding."}

        if delta_qty > 0:
            # Need to buy more
            order_side = "buy"
            old_entry = state["average_entry"]
            cost = delta_qty * current_price
            new_qty = current_qty + delta_qty
            state["average_entry"] = ((old_entry * current_qty) + cost) / new_qty if new_qty > 0 else current_price
            state["positions_qty"] = new_qty
        else:
            # Need to sell some
            order_side = "sell"
            sell_qty = abs(delta_qty)
            profit = (current_price - state["average_entry"]) * sell_qty
            state["positions_qty"] = max(0.0, current_qty - sell_qty)
            state["pnl"] = state.get("pnl", 0.0) + profit
            if state["positions_qty"] == 0:
                state["average_entry"] = 0.0
            delta_qty = sell_qty  # report positive qty in log

        state["orders_count_today"] += 1

        await cls.create_log(
            db,
            "order_placed",
            (
                f"Rebalancing {order_side.upper()} {abs(delta_qty):.4f} units at {current_price:.2f} "
                f"(current {current_pct * 100:.1f}% → target {target_pct * 100:.1f}%)"
            ),
            bot_id=bot.id,
            payload={
                "side": order_side,
                "qty": abs(delta_qty),
                "price": current_price,
                "current_pct": round(current_pct * 100, 2),
                "target_pct": round(target_pct * 100, 2),
                "deviation_pct": round(deviation * 100, 2),
            },
        )
        return {
            "action": order_side,
            "qty": abs(delta_qty),
            "price": current_price,
            "target_pct": target_pct * 100,
            "current_pct": current_pct * 100,
        }

    @classmethod
    async def _execute_trailing_stop_logic(
        cls,
        db: AsyncSession,
        bot: Bot,
        state: Dict[str, Any],
        config: Dict[str, Any],
        current_price: float,
    ) -> Dict[str, Any]:
        """
        Trailing stop bot: tracks a peak price and sells when the price drops
        more than `trailing_pct` (default 5%) from the peak.

        Config keys:
          trailing_pct   : float  — percentage drop from peak to trigger sell (default 5.0)
          order_side     : str    — "buy" (default) or "sell" for initial entry direction
          entry_qty      : float  — qty to buy on entry (default 1.0)

        State keys managed:
          peak_price     : float  — highest observed price since position opened
          positions_qty  : float  — current open qty (0 = no position)
          average_entry  : float  — average entry price
        """
        trailing_pct = float(config.get("trailing_pct", 5.0)) / 100.0
        entry_qty = float(config.get("entry_qty", 1.0))

        positions_qty = float(state.get("positions_qty", 0.0))
        peak_price = float(state.get("peak_price", 0.0))

        # ── No open position: enter long ──────────────────────────────────────
        if positions_qty == 0.0:
            state["positions_qty"] = entry_qty
            state["average_entry"] = current_price
            state["peak_price"] = current_price
            await cls.create_log(
                db,
                "order_placed",
                f"Trailing stop BUY {entry_qty} @ {current_price:.2f}. Tracking peak.",
                bot_id=bot.id,
                payload={"action": "buy", "qty": entry_qty, "price": current_price},
            )
            return {"action": "buy", "qty": entry_qty, "price": current_price}

        # ── Open position: update peak and check stop ─────────────────────────
        if current_price > peak_price:
            state["peak_price"] = current_price
            peak_price = current_price

        stop_price = peak_price * (1.0 - trailing_pct)

        if current_price <= stop_price:
            sold_qty = positions_qty
            state["positions_qty"] = 0.0
            state["average_entry"] = 0.0
            state["peak_price"] = 0.0
            await cls.create_log(
                db,
                "order_placed",
                (
                    f"Trailing stop SELL {sold_qty} @ {current_price:.2f} "
                    f"(peak was {peak_price:.2f}, stop at {stop_price:.2f})"
                ),
                bot_id=bot.id,
                payload={
                    "action": "sell",
                    "qty": sold_qty,
                    "price": current_price,
                    "peak_price": peak_price,
                    "stop_price": stop_price,
                },
            )
            return {
                "action": "sell",
                "qty": sold_qty,
                "price": current_price,
                "peak_price": peak_price,
                "stop_price": stop_price,
            }

        return {
            "action": "hold",
            "reason": (
                f"Current {current_price:.2f} above trailing stop {stop_price:.2f} "
                f"(peak {peak_price:.2f}, trail {trailing_pct * 100:.1f}%)"
            ),
            "peak_price": peak_price,
            "stop_price": stop_price,
        }

    @classmethod
    async def global_kill_switch(cls, db: AsyncSession) -> Dict[str, Any]:
        """
        Global safety kill switch.
        Immediately stops all running bots, liquidates positions, and logs the action.
        """
        stmt = select(Bot).where(Bot.status == "running")
        res = await db.execute(stmt)
        active_bots = res.scalars().all()

        count = 0
        for bot in active_bots:
            bot.status = "paused"
            state = bot.current_state or {}
            
            # Liquidate position
            if state.get("positions_qty", 0.0) > 0:
                old_qty = state["positions_qty"]
                state["positions_qty"] = 0.0
                state["average_entry"] = 0.0
                bot.current_state = state
                await cls.create_log(
                    db,
                    "safety_trigger",
                    f"Bot EMERGENCY STOP: Liquidated position of {old_qty} units.",
                    bot_id=bot.id
                )
            else:
                await cls.create_log(
                    db,
                    "safety_trigger",
                    "Bot EMERGENCY STOP: Bot status set to paused.",
                    bot_id=bot.id
                )
            count += 1

        await db.commit()
        return {"status": "success", "stopped_bots_count": count}
