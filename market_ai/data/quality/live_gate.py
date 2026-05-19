"""Live API data-quality gate.

Missing quality checks are blocked for live decision/execution paths. A warning
state is allowed but surfaced to callers so downstream contracts can downgrade
confidence or annotate risk.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Optional

from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from market_ai.db.models import DataQualityCheck


BLOCKING_STATUSES = {"missing", "failed", "stale", "incomplete", "adjustment_pending"}
WARNING_STATUSES = {"warning"}


@dataclass
class LiveQualityGateResult:
    asset_id: int
    status: str
    allowed: bool
    issues: list[dict[str, Any]] = field(default_factory=list)
    checked_at: Optional[datetime] = None

    @property
    def is_warning(self) -> bool:
        return self.status in WARNING_STATUSES


class LiveDataQualityError(Exception):
    """Raised when a live API path must reject unsafe data."""

    def __init__(self, result: LiveQualityGateResult) -> None:
        self.result = result
        super().__init__(self.detail)

    @property
    def detail(self) -> dict[str, Any]:
        return {
            "message": f"Live path blocked because data quality is '{self.result.status}'.",
            "quality_status": self.result.status,
            "quality_issues": self.result.issues,
            "checked_at": self.result.checked_at.isoformat() if self.result.checked_at else None,
        }


async def get_live_quality_status(
    db: AsyncSession,
    asset_id: int,
) -> LiveQualityGateResult:
    result = await db.execute(
        select(DataQualityCheck)
        .where(DataQualityCheck.asset_id == asset_id)
        .order_by(desc(DataQualityCheck.checked_at), desc(DataQualityCheck.check_date))
        .limit(1)
    )
    row = result.scalar_one_or_none()
    if row is None:
        return LiveQualityGateResult(
            asset_id=asset_id,
            status="missing",
            allowed=False,
            issues=[{"check": "data_quality", "severity": "error", "detail": "No data quality check exists."}],
        )

    status = str(row.status or "missing").lower()
    issues = row.issues or []
    return LiveQualityGateResult(
        asset_id=asset_id,
        status=status,
        allowed=status not in BLOCKING_STATUSES,
        issues=issues if isinstance(issues, list) else [issues],
        checked_at=row.checked_at,
    )


async def assert_live_quality_allowed(
    db: AsyncSession,
    asset_id: int,
) -> LiveQualityGateResult:
    result = await get_live_quality_status(db, asset_id)
    if not result.allowed:
        raise LiveDataQualityError(result)
    return result

