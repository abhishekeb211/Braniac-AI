"""
Celery task: Find trading setups.
"""

import asyncio
import logging

from services.worker.celery_app import app
from market_ai.db.session import AsyncSessionLocal
from market_ai.strategies.setup_engine import SetupEngine

logger = logging.getLogger(__name__)

@app.task(name="services.worker.tasks.find_setups.scan_and_generate_setups", bind=True)
def scan_and_generate_setups(self):
    """
    Instantiates the SetupEngine to scan recent pattern events
    and generate TradingSetups based on the 8-point checklist.
    """
    asyncio.run(_scan_and_generate())

async def _scan_and_generate():
    async with AsyncSessionLocal() as db:
        engine = SetupEngine(db)
        try:
            await engine.scan_and_generate_setups()
        except Exception as e:
            logger.error(f"Error scanning for setups: {e}")
