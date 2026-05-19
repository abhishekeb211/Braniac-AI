"""Celery task for the coordinated single-run StockAI pipeline."""

from __future__ import annotations

import asyncio
import logging
from typing import Any

from services.worker.celery_app import app

logger = logging.getLogger(__name__)


@app.task(name="services.worker.tasks.pipeline.run_pipeline_once", bind=True)
def run_pipeline_once(self, payload: dict[str, Any]) -> dict[str, Any]:
    try:
        return asyncio.run(_run_pipeline_once(payload))
    except Exception as exc:
        logger.exception("Single-run pipeline failed: %s", exc)
        raise self.retry(exc=exc, countdown=300, max_retries=1)


async def _run_pipeline_once(payload: dict[str, Any]) -> dict[str, Any]:
    from market_ai.db.session import AsyncSessionLocal
    from market_ai.pipeline import PipelineOrchestrator

    async with AsyncSessionLocal() as db:
        orchestrator = PipelineOrchestrator(db)
        result = await orchestrator.run(
            run_id=payload.get("run_id"),
            symbols=payload.get("symbols"),
            stages=payload.get("stages"),
            force_recompute=bool(payload.get("force_recompute", False)),
            freshness_minutes=int(payload.get("freshness_minutes", 1440)),
            include_intraday=bool(payload.get("include_intraday", False)),
            generate_report=bool(payload.get("generate_report", True)),
            trigger=payload.get("trigger", "celery"),
        )
        
        # Trigger event-driven paper trading scan and close checks
        try:
            from services.worker.tasks.auto_trader import auto_trade_scan, auto_trade_close_check
            auto_trade_scan.delay()
            auto_trade_close_check.delay()
            logger.info("Triggered event-driven auto-trade scan and close check.")
        except Exception as e:
            logger.error(f"Failed to trigger auto-trade tasks: {e}")
            
        return result

