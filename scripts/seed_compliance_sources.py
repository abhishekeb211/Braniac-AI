"""
Seed script to populate the company_sources table with approved market data vendors.
"""

import asyncio
import logging

from market_ai.db.session import AsyncSessionLocal
from market_ai.db.models import CompanySource
from sqlalchemy import select

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

APPROVED_VENDORS = [
    {
        "name": "Yahoo Finance",
        "source_type": "api",
        "url": "https://finance.yahoo.com",
        "license_type": "public_free",
        "allowed_usage": "internal_research_only",
        "source_tier": 2,
    },
    {
        "name": "CCXT Crypto Exchanges",
        "source_type": "api",
        "url": "https://github.com/ccxt/ccxt",
        "license_type": "public_free",
        "allowed_usage": "internal_research_only",
        "source_tier": 2,
    },
    {
        "name": "BSE Bhavcopy",
        "source_type": "official_filing",
        "url": "https://www.bseindia.com",
        "license_type": "public_free",
        "allowed_usage": "full_content",
        "source_tier": 1,
    },
    {
        "name": "Angel One SmartAPI",
        "source_type": "brokerage",
        "url": "https://smartapi.angelbroking.com",
        "license_type": "private_api",
        "allowed_usage": "internal_research_only",
        "source_tier": 1,
    },
]

async def seed_sources():
    async with AsyncSessionLocal() as db:
        for vendor_data in APPROVED_VENDORS:
            result = await db.execute(
                select(CompanySource).where(CompanySource.name == vendor_data["name"])
            )
            existing = result.scalar_one_or_none()
            if not existing:
                source = CompanySource(**vendor_data)
                db.add(source)
                logger.info(f"Added source: {vendor_data['name']}")
            else:
                logger.info(f"Source {vendor_data['name']} already exists.")
        
        await db.commit()
        logger.info("Compliance sources seeded successfully.")

if __name__ == "__main__":
    asyncio.run(seed_sources())
