"""
Celery task: Process pending corporate actions.
"""

import asyncio
import logging

from sqlalchemy import select

from services.worker.celery_app import app
from market_ai.db.session import AsyncSessionLocal
from market_ai.db.models import CorporateAction
from market_ai.data.actions.adjustment_engine import apply_corporate_actions

logger = logging.getLogger(__name__)

@app.task(name="services.worker.tasks.corporate_actions.process_pending_actions", bind=True)
def process_pending_actions(self):
    """
    Finds all assets with pending corporate actions and applies them.
    Runs periodically via Celery Beat.
    """
    asyncio.run(_process_pending())

async def _process_pending():
    async with AsyncSessionLocal() as db:
        result = await db.execute(
            select(CorporateAction.asset_id)
            .where(CorporateAction.applied == False)
            .distinct()
        )
        asset_ids = result.scalars().all()
        
        for asset_id in asset_ids:
            try:
                await apply_corporate_actions(db, asset_id)
            except Exception as e:
                logger.error(f"Error applying corporate actions for asset {asset_id}: {e}")
