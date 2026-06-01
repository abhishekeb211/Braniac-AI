"""
Rule Engine for executing no-code automation rules.
"""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from market_ai.db.models import AutomationRule, BotLog, Asset, OhlcvBar, TechnicalIndicator, Signal
from market_ai.data.quality.live_gate import assert_live_quality_allowed
from market_ai.risk.profile_engine import get_low_risk_engine
from market_ai.signals.contract import normalize_action_class, normalize_signal

logger = logging.getLogger(__name__)


class RuleEngine:
    """
    Engine to evaluate and execute no-code automation rules based on real-time
    prices, indicator values, and position P&L levels.
    """

    @classmethod
    async def evaluate_rules(
        cls,
        db: AsyncSession,
        asset_id: int,
        current_price: float,
        current_pnl: float = 0.0,
    ) -> List[Dict[str, Any]]:
        """
        Fetches active automation rules for the asset and evaluates triggers.
        Triggers matched can place orders or send alerts.
        """
        stmt = (
            select(AutomationRule)
            .where(AutomationRule.asset_id == asset_id)
            .where(AutomationRule.is_active == True)
        )
        res = await db.execute(stmt)
        rules = res.scalars().all()

        triggered_actions = []

        for rule in rules:
            try:
                is_triggered = await cls._check_trigger(db, rule, current_price, current_pnl)
                if is_triggered:
                    action_res = await cls._execute_action(db, rule, current_price)
                    triggered_actions.append({
                        "rule_id": rule.id,
                        "rule_name": rule.name,
                        "action": action_res
                    })
            except Exception as e:
                logger.error(f"Error evaluating rule {rule.id}: {e}", exc_info=True)
                # Write an error log
                from market_ai.automation.bot_engine import BotEngine
                await BotEngine.create_log(
                    db,
                    "error",
                    f"Rule evaluation failed: {str(e)}",
                    rule_id=rule.id
                )

        return triggered_actions

    @classmethod
    async def _check_trigger(
        cls,
        db: AsyncSession,
        rule: AutomationRule,
        current_price: float,
        current_pnl: float,
    ) -> bool:
        """Evaluates whether the trigger condition for a rule is satisfied."""
        trigger_type = rule.trigger_type.lower()
        config = rule.trigger_config or {}

        if trigger_type == "price_cross":
            target = config.get("value", 0.0)
            direction = config.get("direction", "cross") # "above" | "below" | "cross"
            last_price = config.get("last_price", current_price)
            
            # Save current price as last_price in trigger config for next check
            config["last_price"] = current_price
            rule.trigger_config = config
            
            if direction == "above":
                return last_price <= target < current_price
            elif direction == "below":
                return last_price >= target > current_price
            else: # cross
                return (last_price <= target < current_price) or (last_price >= target > current_price)

        elif trigger_type == "indicator_condition":
            indicator_name = config.get("indicator") # e.g., "rsi_14"
            operator = config.get("operator", "gt") # "gt" | "lt" | "eq"
            threshold = config.get("value", 50.0)

            if not indicator_name:
                return False

            # Query the latest indicator value for this asset
            stmt = (
                select(TechnicalIndicator)
                .where(TechnicalIndicator.asset_id == rule.asset_id)
                .where(TechnicalIndicator.name == indicator_name)
                .order_by(TechnicalIndicator.indicator_date.desc())
                .limit(1)
            )
            res = await db.execute(stmt)
            indicator = res.scalar_one_or_none()

            if not indicator or indicator.value is None:
                return False

            val = indicator.value
            if operator in ("gt", "greater_than"):
                return val > threshold
            elif operator in ("lt", "less_than"):
                return val < threshold
            elif operator in ("eq", "equal"):
                return abs(val - threshold) < 0.0001

        elif trigger_type == "pnl_level":
            operator = config.get("operator", "lt") # e.g., "lt" for max loss stop
            threshold = config.get("value", -100.0)

            if operator in ("gt", "greater_than"):
                return current_pnl > threshold
            elif operator in ("lt", "less_than"):
                return current_pnl < threshold

        return False

    @classmethod
    async def _execute_action(
        cls,
        db: AsyncSession,
        rule: AutomationRule,
        current_price: float,
    ) -> Dict[str, Any]:
        """Simulates executing the action side of a triggered rule."""
        action_type = rule.action_type.lower()
        config = rule.action_config or {}

        from market_ai.automation.bot_engine import BotEngine
        from market_ai.notifications.dispatcher import get_dispatcher

        if action_type == "alert":
            msg = config.get("message", f"Rule {rule.name} triggered.")
            await BotEngine.create_log(
                db,
                "info",
                f"ALERT: {msg} (Price: {current_price})",
                rule_id=rule.id,
                payload={"price": current_price}
            )
            # Push to all configured notification channels (non-blocking — failures logged, not raised)
            await get_dispatcher().dispatch(
                message=msg,
                rule_name=rule.name,
                price=current_price,
                extra={"rule_id": rule.id},
            )
            return {"type": "alert", "message": msg}

        elif action_type == "order":
            await assert_live_quality_allowed(db, rule.asset_id)

            side = config.get("side", "BUY")
            qty = config.get("qty", 1.0)
            
            # Simple validation
            if qty <= 0:
                raise ValueError("Order quantity must be positive.")

            latest_signal_res = await db.execute(
                select(Signal)
                .where(Signal.asset_id == rule.asset_id)
                .order_by(Signal.created_at.desc())
                .limit(1)
            )
            latest_signal = latest_signal_res.scalar_one_or_none()
            if latest_signal is None:
                await BotEngine.create_log(
                    db,
                    "safety_trigger",
                    "Automation order blocked: no signal is available for LOW_RISK execution.",
                    rule_id=rule.id,
                )
                return {"type": "order", "status": "blocked", "reason": "No executable signal available."}

            signal_value = normalize_signal(latest_signal.signal)
            action_class = normalize_action_class(latest_signal.action_class)
            side_value = normalize_signal(side)
            if signal_value != side_value:
                await BotEngine.create_log(
                    db,
                    "safety_trigger",
                    f"Automation order blocked: latest signal is {signal_value}, requested side is {side_value}.",
                    rule_id=rule.id,
                    payload={"signal_id": latest_signal.id},
                )
                return {"type": "order", "status": "blocked", "reason": "Requested side does not match latest signal."}

            decision = get_low_risk_engine().evaluate_signal(
                signal=signal_value,
                action_class=action_class,
                entry_price=float(latest_signal.entry_price) if latest_signal.entry_price is not None else current_price,
                stop_loss=float(latest_signal.stop_loss) if latest_signal.stop_loss is not None else None,
                target_1=float(latest_signal.target_1) if latest_signal.target_1 is not None else None,
            )
            if not decision.allowed:
                await BotEngine.create_log(
                    db,
                    "safety_trigger",
                    decision.reason,
                    rule_id=rule.id,
                    payload={"signal_id": latest_signal.id, "violations": decision.violations},
                )
                return {"type": "order", "status": "blocked", "reason": decision.reason}

            await BotEngine.create_log(
                db,
                "order_placed",
                f"Automation rule placed mock {side} order for {qty} units at {current_price:.2f}.",
                rule_id=rule.id,
                payload={"side": side, "qty": qty, "price": current_price}
            )
            return {"type": "order", "side": side, "qty": qty, "price": current_price}

        elif action_type == "webhook":
            url = config.get("url", "http://example.com/webhook")
            await BotEngine.create_log(
                db,
                "info",
                f"Webhook triggered to {url}.",
                rule_id=rule.id,
                payload={"url": url, "price": current_price}
            )
            return {"type": "webhook", "url": url}

        return {"type": "unknown"}
