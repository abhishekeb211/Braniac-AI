import asyncio
import logging
from market_ai.db.session import AsyncSessionLocal
from market_ai.db.models import PaperTrade, Bot, Asset
from sqlalchemy import select, desc

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

async def main():
    async with AsyncSessionLocal() as db:
        logger.info("Running history query...")
        stmt = (
            select(PaperTrade, Bot.name, Asset.internal_symbol)
            .join(Bot, PaperTrade.bot_id == Bot.id)
            .join(Asset, PaperTrade.asset_id == Asset.id)
            .order_by(desc(PaperTrade.created_at))
            .limit(50)
        )
        result = await db.execute(stmt)
        logger.info("Query completed. Rows fetched.")
        
        count = 0
        for row in result:
            count += 1
        logger.info("Total rows: %d", count)

if __name__ == "__main__":
    asyncio.run(main())
