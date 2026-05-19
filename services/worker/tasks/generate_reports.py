from __future__ import annotations

import asyncio
import logging

from market_ai.db.session import AsyncSessionLocal
from market_ai.reporting.generator import ReportGenerator
from services.worker.celery_app import app

logger = logging.getLogger(__name__)


@app.task(name="tasks.generate_daily_report")
def generate_daily_report_task() -> dict:
    """
    Celery task wrapper to execute report generation asynchronously.
    """
    logger.info("Starting Daily Intelligence Report generation background task...")
    
    async def run():
        async with AsyncSessionLocal() as db:
            generator = ReportGenerator(db)
            return await generator.generate_daily_report()

    loop = asyncio.get_event_loop()
    if loop.is_running():
        # Schedule task inside running event loop (e.g. if testing inside existing loop context)
        future = asyncio.run_coroutine_threadsafe(run(), loop)
        return future.result()
    else:
        return loop.run_until_complete(run())
