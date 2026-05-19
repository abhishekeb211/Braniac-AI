"""
Celery task: daily feature drift check across all active assets.

Schedule: daily at 02:00 UTC (after US close + overnight ingestion).
Results logged to data_source_audit with data_type="drift_check".
"""

from __future__ import annotations

import asyncio
import logging

from celery import shared_task
from sqlalchemy import select

logger = logging.getLogger(__name__)


@shared_task(name="services.worker.tasks.check_drift.run_drift_check", bind=True, max_retries=1)
def run_drift_check(self):
    """Run PSI drift check for all active assets and log results."""
    try:
        asyncio.run(_run_drift_check_async())
    except Exception as exc:
        logger.exception("Drift check failed: %s", exc)
        raise self.retry(exc=exc, countdown=300)


async def _run_drift_check_async() -> None:
    from market_ai.db.session import AsyncSessionLocal
    from market_ai.db.models import Asset, DataSourceAudit
    from market_ai.monitoring.drift import DriftDetector

    detector = DriftDetector()

    async with AsyncSessionLocal() as db:
        result = await db.execute(select(Asset).where(Asset.active == True))
        assets = result.scalars().all()

        logger.info("Drift check: scanning %d assets", len(assets))
        alerts = 0

        for asset in assets:
            try:
                report = await detector.check_asset(asset.id, db)
                status = "alert" if report.get("alert") else "ok"
                if report.get("alert"):
                    alerts += 1
                    logger.warning(
                        "DRIFT ALERT: %s  max_psi=%.4f  flags=%s",
                        asset.internal_symbol,
                        report["max_psi"],
                        report["drift_flags"],
                    )

                audit = DataSourceAudit(
                    asset_id=asset.id,
                    source="drift_detector",
                    provider_symbol=asset.internal_symbol,
                    data_type="drift_check",
                    rows_fetched=len(report.get("feature_psi", {})),
                    rows_inserted=0,
                    status=status,
                    error_message=str(report.get("drift_flags")) if report.get("alert") else None,
                )
                db.add(audit)
            except Exception as exc:
                logger.warning("Drift check failed for %s: %s", asset.internal_symbol, exc)

        await db.commit()
        logger.info("Drift check complete. Alerts: %d / %d assets", alerts, len(assets))
