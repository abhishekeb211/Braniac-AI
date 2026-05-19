"""
Signal Blocking Rules Engine.

Reads the latest DataQualityCheck for a given symbol/date and exposes
per-pipeline gates that prevent downstream computation when data quality
is insufficient.
"""

from __future__ import annotations

from datetime import date, datetime, timezone
from typing import Optional

from sqlalchemy import select, desc

# Status constants
STATUS_CLEAN = "clean"
STATUS_WARNING = "warning"
STATUS_INCOMPLETE = "incomplete"
STATUS_FAILED = "failed"
STATUS_STALE = "stale"
STATUS_ADJUSTMENT_PENDING = "adjustment_pending"

# Gate definitions: status values that BLOCK each pipeline stage
_BLOCK_INDICATORS = {STATUS_FAILED, STATUS_STALE}
_BLOCK_PATTERNS   = {STATUS_INCOMPLETE, STATUS_FAILED, STATUS_STALE}
_BLOCK_SETUP      = {STATUS_ADJUSTMENT_PENDING, STATUS_FAILED, STATUS_STALE}
_BLOCK_SIGNAL     = {STATUS_STALE, STATUS_FAILED}


async def get_quality_status(
    db,
    asset_id: int,
    reference_date: Optional[date] = None,
) -> Optional[str]:
    """Return the latest quality status for *asset_id*.

    If *reference_date* is given, only rows with check_date <= reference_date
    are considered (useful for backtesting).
    """
    from market_ai.db.models import DataQualityCheck  # local import avoids circular

    stmt = (
        select(DataQualityCheck.status)
        .where(DataQualityCheck.asset_id == asset_id)
        .order_by(desc(DataQualityCheck.check_date))
        .limit(1)
    )
    if reference_date is not None:
        ref_dt = datetime.combine(reference_date, datetime.min.time()).replace(
            tzinfo=timezone.utc
        )
        stmt = stmt.where(DataQualityCheck.check_date <= ref_dt)

    result = await db.execute(stmt)
    row = result.scalar_one_or_none()
    return row


async def can_compute_indicators(db, asset_id: int) -> bool:
    """False when data quality is too poor to compute technical indicators."""
    status = await get_quality_status(db, asset_id)
    if status is None:
        return False
    return status not in _BLOCK_INDICATORS


async def can_detect_patterns(db, asset_id: int) -> bool:
    """False when data quality is too poor to detect chart patterns."""
    status = await get_quality_status(db, asset_id)
    if status is None:
        return False
    return status not in _BLOCK_PATTERNS


async def can_evaluate_setup(db, asset_id: int) -> bool:
    """False when a corporate-action adjustment is pending or data is failed/stale."""
    status = await get_quality_status(db, asset_id)
    if status is None:
        return False
    return status not in _BLOCK_SETUP


async def can_generate_signal(db, asset_id: int) -> bool:
    """False when data is stale or failed — no actionable signals allowed."""
    status = await get_quality_status(db, asset_id)
    if status is None:
        return False
    return status not in _BLOCK_SIGNAL
