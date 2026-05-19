import functools
import logging
from typing import Callable, Any, Optional
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_

from market_ai.db.models import Asset, DataQualityCheck

logger = logging.getLogger("blocking_guard")

class SignalBlockedException(Exception):
    """Exception raised when signal generation is blocked due to poor data quality."""
    pass

def gate_signal_generation(func: Callable) -> Callable:
    """
    Decorator to prevent downstream pipelines from running if data quality issues are detected.
    Expected signature of wrapped function: async def func(db: AsyncSession, asset_id: int, *args, **kwargs)
    """
    @functools.wraps(func)
    async def wrapper(db: AsyncSession, asset_id: int, *args, **kwargs) -> Any:
        # 1. Fetch asset symbol
        asset_res = await db.execute(select(Asset).where(Asset.id == asset_id))
        asset = asset_res.scalar_one_or_none()
        sym = asset.internal_symbol if asset else f"ID_{asset_id}"

        # 2. Query the latest data quality check status
        dq_res = await db.execute(
            select(DataQualityCheck)
            .where(DataQualityCheck.asset_id == asset_id)
            .order_by(DataQualityCheck.checked_at.desc())
            .limit(1)
        )
        dq_check = dq_res.scalar_one_or_none()

        status = dq_check.status.lower() if dq_check else "clean"

        # 3. Assess status
        blocked_statuses = {"failed", "stale", "adjustment_pending"}
        if status in blocked_statuses:
            msg = f"SIGNAL GENERATION BLOCKED. Asset {sym} matches status: {status.upper()}. Ingestion checks required."
            logger.error(msg)
            raise SignalBlockedException(msg)

        logger.info(f"Data validation passed. Signal generation allowed for asset {sym}.")
        return await wrapper_original(db, asset_id, *args, **kwargs)

    # Allow custom implementation to proceed cleanly
    async def wrapper_original(db: AsyncSession, asset_id: int, *args, **kwargs):
        return await func(db, asset_id, *args, **kwargs)

    return wrapper
