"""
Maintenance tasks for the StockAI platform.
"""

from __future__ import annotations

import logging
from services.worker.celery_app import app
from scripts.db_backup import run_backup
from market_ai.db.session import AsyncSessionLocal
from market_ai.reporting.generator import ReportGenerator

logger = logging.getLogger(__name__)

@app.task(name="services.worker.tasks.maintenance.run_db_backup")
def run_db_backup():
    """
    Periodic task to backup the PostgreSQL database to MinIO.
    """
    logger.info("Starting scheduled database backup task...")
    try:
        run_backup()
        logger.info("Scheduled database backup completed successfully.")
        return {"status": "success"}
    except Exception as exc:
        logger.error("Scheduled database backup failed: %s", exc)
        return {"status": "failed", "error": str(exc)}


@app.task(name="services.worker.tasks.maintenance.generate_daily_report")
def generate_daily_report():
    """Celery task to generate the daily market intelligence report."""
    import asyncio
    
    async def _run():
        async with AsyncSessionLocal() as db:
            generator = ReportGenerator(db)
            report_path = await generator.generate_daily_summary()
            logger.info("Daily report generated at: %s", report_path)
            return report_path
            
    try:
        path = asyncio.run(_run())
        return {"status": "success", "report_path": path}
    except Exception as exc:
        logger.error("Daily report generation failed: %s", exc)
        return {"status": "failed", "error": str(exc)}

