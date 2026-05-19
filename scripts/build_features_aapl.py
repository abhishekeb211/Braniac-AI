import asyncio
import logging
from market_ai.db.session import AsyncSessionLocal
from market_ai.db.models import Asset
from market_ai.features.feature_builder import FeatureBuilder
from sqlalchemy import select

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

async def main():
    async with AsyncSessionLocal() as db:
        # Find asset
        stmt = select(Asset).where(Asset.internal_symbol == "US_EQ_AAPL")
        result = await db.execute(stmt)
        asset = result.scalar_one_or_none()
        
        if not asset:
            logger.error("Asset US_EQ_AAPL not found!")
            return
            
        logger.info("Building features for %s", asset.internal_symbol)
        builder = FeatureBuilder(db)
        inserted = await builder.build_and_store(asset, overwrite=True)
        logger.info("Inserted %d feature rows", inserted)

if __name__ == "__main__":
    asyncio.run(main())
