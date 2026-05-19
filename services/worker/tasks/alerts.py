from __future__ import annotations

import logging
from datetime import datetime, timezone
from celery import shared_task
from sqlalchemy import select, desc
from market_ai.db.session import AsyncSessionLocal
from market_ai.db.models import AutomationRule, Asset, OhlcvBar, BotLog

logger = logging.getLogger(__name__)

@shared_task(name="evaluate_alerts", bind=True, max_retries=1)
def evaluate_alerts(self):
    """
    Periodic task to evaluate alert rules.
    """
    import asyncio
    loop = asyncio.new_event_loop()
    try:
        result = loop.run_until_complete(_async_evaluate_alerts())
        return result
    except Exception as exc:
        logger.exception("Alert evaluation failed: %s", exc)
        return {"status": "error", "error": str(exc)}
    finally:
        loop.close()

async def _async_evaluate_alerts():
    async with AsyncSessionLocal() as db:
        # Fetch active alert rules
        result = await db.execute(
            select(AutomationRule, Asset)
            .join(Asset, AutomationRule.asset_id == Asset.id)
            .where(AutomationRule.action_type == "alert", AutomationRule.is_active == True)
        )
        rules = result.all()
        
        triggered_count = 0
        
        for rule, asset in rules:
            # Get latest price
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
            trigger_price = float(rule.trigger_config.get("price", 0.0))
            
            triggered = False
            message = ""
            
            if rule.trigger_type == "price_above" and current_price > trigger_price:
                triggered = True
                message = f"Alert triggered: {asset.internal_symbol} price {current_price} crossed above {trigger_price}"
            elif rule.trigger_type == "price_below" and current_price < trigger_price:
                triggered = True
                message = f"Alert triggered: {asset.internal_symbol} price {current_price} crossed below {trigger_price}"
                
            if triggered:
                # Log the trigger
                log = BotLog(
                    rule_id=rule.id,
                    log_type="alert_triggered",
                    message=message,
                    payload={"current_price": current_price, "trigger_price": trigger_price},
                    created_at=datetime.now(timezone.utc)
                )
                db.add(log)
                
                # Deactivate rule (assume one-time for now to avoid spam)
                rule.is_active = False
                db.add(rule)
                
                triggered_count += 1
                
        await db.commit()
        
    return {
        "status": "completed",
        "triggered": triggered_count,
        "timestamp": datetime.now(timezone.utc).isoformat()
    }
