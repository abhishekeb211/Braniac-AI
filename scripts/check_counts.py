import asyncio
import logging
from market_ai.db.session import AsyncSessionLocal
from market_ai.db.models import PaperTrade, TechnicalIndicator
from sqlalchemy import func, select

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

async def main():
    async with AsyncSessionLocal() as db:
        # Check TechnicalIndicator count
        stmt = select(func.count()).select_from(TechnicalIndicator)
        result = await db.execute(stmt)
        count = result.scalar()
        logger.info("TechnicalIndicator count: %d", count)
        
        # Check PaperTrade count
        stmt = select(func.count()).select_from(PaperTrade)
        result = await db.execute(stmt)
        count = result.scalar()
        logger.info("PaperTrade count: %d", count)

if __name__ == "__main__":
    asyncio.run(main())
