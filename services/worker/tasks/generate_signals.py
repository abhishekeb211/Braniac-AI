"""
Celery task: daily signal generation for all active assets.

Schedule: daily at 12:00 UTC — after US pre-market, after India close + indicators.

For each active asset:
  1. Verify technical indicators have been computed today.
  2. Run SignalBuilder to produce a research signal.
  3. Persist signal to DB.
  4. Log outcome to data_source_audit.

This task is safe to run multiple times — it will create a new signal row
each time but does NOT replace existing rows (audit trail is preserved).
"""

from __future__ import annotations

import asyncio
import logging

from celery import shared_task
from sqlalchemy import select

logger = logging.getLogger(__name__)


@shared_task(
    name="services.worker.tasks.generate_signals.generate_daily_signals",
    bind=True,
    max_retries=1,
)
def generate_daily_signals(self):
    """Generate research signals for all active assets."""
    try:
        asyncio.run(_generate_async())
    except Exception as exc:
        logger.exception("Signal generation task failed: %s", exc)
        raise self.retry(exc=exc, countdown=300)


async def _generate_async() -> None:
    from market_ai.db.session import AsyncSessionLocal
    from market_ai.db.models import Asset, DataSourceAudit
    from market_ai.signals.signal_builder import SignalBuilder

    async with AsyncSessionLocal() as db:
        result = await db.execute(select(Asset).where(Asset.active == True))
        assets = result.scalars().all()

        logger.info("Signal generation: processing %d assets", len(assets))

        generated = 0
        rejected  = 0
        errors    = 0

        for asset in assets:
            try:
                builder = SignalBuilder(db, timeframe="1d")
                sig = await builder.build(asset.id, asset.internal_symbol)

                outcome = sig.get("action_class", "REJECT")
                if outcome == "REJECT":
                    rejected += 1
                else:
                    generated += 1

                logger.debug(
                    "Signal for %s: %s %s (confidence=%.3f)",
                    asset.internal_symbol,
                    sig.get("direction"),
                    outcome,
                    sig.get("confidence", 0.0),
                )

                audit = DataSourceAudit(
                    asset_id=asset.id,
                    source="signal_generator",
                    provider_symbol=asset.internal_symbol,
                    data_type="signal",
                    rows_fetched=1,
                    rows_inserted=1 if sig.get("id") else 0,
                    rows_skipped=0,
                    status="success" if sig.get("id") else "error",
                    ingestion_status="success" if sig.get("id") else "failed",
                    error_message=sig.get("rejection_reason") if outcome == "REJECT" else None,
                )
                db.add(audit)

            except Exception as exc:
                logger.warning("Signal failed for %s: %s", asset.internal_symbol, exc)
                errors += 1

        await db.commit()
        logger.info(
            "Signal generation complete. generated=%d rejected=%d errors=%d / %d assets",
            generated,
            rejected,
            errors,
            len(assets),
        )
