"""
Corporate action adjustment engine.
Applies mathematical scalars to historical OHLCV data to adjust for stock splits, bonuses, and dividends.
"""

import logging
from datetime import datetime, timezone
from typing import Optional

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update

from market_ai.db.models import CorporateAction, OhlcvBar, AuditLog

logger = logging.getLogger(__name__)

async def apply_corporate_actions(db: AsyncSession, asset_id: int, user_id: Optional[int] = None) -> int:
    """
    Finds all unapplied corporate actions for an asset and applies them chronologically.
    Returns the number of actions applied.
    """
    logger.info("[START] apply_corporate_actions | asset_id=%s, user_id=%s", asset_id, user_id)
    try:
        result = await db.execute(
            select(CorporateAction)
            .where(CorporateAction.asset_id == asset_id, CorporateAction.applied == False)
            .order_by(CorporateAction.action_date.asc())
        )
        actions = result.scalars().all()
        
        if not actions:
            logger.info("[SUCCESS] apply_corporate_actions completed with 0 unapplied actions.")
            return 0

        applied_count = 0
        for action in actions:
            factor = action.adjustment_factor
            if factor is None or factor <= 0:
                logger.warning(
                    "[MITIGATED] Skipping corporate action %s due to invalid adjustment factor: %s",
                    action.id, factor
                )
                continue

            # Mathematical adjustment for prices before the action_date
            # Prices are divided by factor, Volume is multiplied by factor
            # Example: 2:1 split -> factor = 2 -> price = price / 2, volume = volume * 2
            
            stmt = (
                update(OhlcvBar)
                .where(OhlcvBar.asset_id == asset_id, OhlcvBar.time < action.action_date)
                .values(
                    open=OhlcvBar.open / factor,
                    high=OhlcvBar.high / factor,
                    low=OhlcvBar.low / factor,
                    close=OhlcvBar.close / factor,
                    volume=OhlcvBar.volume * factor
                )
            )
            
            await db.execute(stmt)
            
            action.applied = True
            action.applied_at = datetime.now(timezone.utc)
            applied_count += 1

            if user_id is not None:
                db.add(AuditLog(
                    user_id=user_id,
                    action="apply_corporate_action",
                    entity_type="corporate_action",
                    entity_id=str(action.id),
                    payload={"asset_id": asset_id, "factor": float(factor), "type": action.action_type},
                    outcome="success"
                ))

        await db.commit()
        logger.info(
            "[SUCCESS] Applied %d corporate actions for asset %d",
            applied_count, asset_id
        )
        return applied_count

    except Exception as exc:
        logger.error(
            "[CRITICAL FAILURE] apply_corporate_actions failed unexpectedly for asset_id=%s. Details: %s",
            asset_id, str(exc), exc_info=True
        )
        await db.rollback()
        return 0

async def rollback_corporate_action(db: AsyncSession, action_id: int, user_id: Optional[int] = None) -> bool:
    """
    Rolls back a previously applied corporate action by applying the inverse scalar.
    """
    logger.info("[START] rollback_corporate_action | action_id=%s, user_id=%s", action_id, user_id)
    try:
        result = await db.execute(
            select(CorporateAction).where(CorporateAction.id == action_id)
        )
        action = result.scalar_one_or_none()
        
        if not action:
            logger.warning("[MITIGATED] Corporate action %s not found for rollback.", action_id)
            return False
            
        if not action.applied:
            logger.info("[MITIGATED] Corporate action %s was not marked as applied.", action_id)
            return False
            
        factor = action.adjustment_factor
        if factor is None or factor <= 0:
            logger.warning("[MITIGATED] Corporate action %s has invalid factor: %s.", action_id, factor)
            return False

        # Inverse adjustment
        stmt = (
            update(OhlcvBar)
            .where(OhlcvBar.asset_id == action.asset_id, OhlcvBar.time < action.action_date)
            .values(
                open=OhlcvBar.open * factor,
                high=OhlcvBar.high * factor,
                low=OhlcvBar.low * factor,
                close=OhlcvBar.close * factor,
                volume=OhlcvBar.volume / factor
            )
        )
        
        await db.execute(stmt)
        
        action.applied = False
        action.applied_at = None

        if user_id is not None:
            db.add(AuditLog(
                user_id=user_id,
                action="rollback_corporate_action",
                entity_type="corporate_action",
                entity_id=str(action.id),
                payload={"asset_id": action.asset_id, "factor": float(factor), "type": action.action_type},
                outcome="success"
            ))

        await db.commit()
        logger.info("[SUCCESS] Rolled back corporate action %s successfully.", action_id)
        return True

    except Exception as exc:
        logger.error(
            "[CRITICAL FAILURE] rollback_corporate_action failed unexpectedly for action_id=%s. Details: %s",
            action_id, str(exc), exc_info=True
        )
        await db.rollback()
        return False

async def apply_backward_adjustments(db: AsyncSession, asset_id: int, split_ratio: float) -> int:
    """
    Applies a backward adjustment multiplier across an asset's historical pricing table.
    
    Parameters:
        db: AsyncSession - Database session context.
        asset_id: int - Target asset.
        split_ratio: float - Decimal adjustment multiplier (e.g. 0.5 for 2:1 split).
        
    Returns:
        int - Count of historical candle bars successfully adjusted and rewritten.
    """
    if split_ratio <= 0:
        raise ValueError("Adjustment split_ratio must be positive and non-zero.")
        
    result = await db.execute(
        select(OhlcvBar).where(OhlcvBar.asset_id == asset_id)
    )
    bars = result.scalars().all()
    count = len(bars)
    
    if count == 0:
        logger.info(f"Price adjustment complete. Adjusted 0 rows for asset {asset_id}.")
        return 0

    stmt = (
        update(OhlcvBar)
        .where(OhlcvBar.asset_id == asset_id)
        .values(
            open=OhlcvBar.open * split_ratio,
            high=OhlcvBar.high * split_ratio,
            low=OhlcvBar.low * split_ratio,
            close=OhlcvBar.close * split_ratio,
            volume=OhlcvBar.volume / split_ratio
        )
    )
    
    try:
        await db.execute(stmt)
        await db.commit()
    except Exception as exc:
        await db.rollback()
        msg = f"Adjustment failed. Database lock error while updating historical bars: {exc}"
        logger.critical(msg)
        raise
        
    logger.info(f"Price adjustment complete. Adjusted {count} rows for asset {asset_id}.")
    return count

