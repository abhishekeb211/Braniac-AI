import asyncio
from sqlalchemy import text
from market_ai.db.session import AsyncSessionLocal

async def add_cols():
    async with AsyncSessionLocal() as session:
        # Run raw SQL to alter the table
        await session.execute(text("ALTER TABLE assets ADD COLUMN IF NOT EXISTS zerodha_token BIGINT;"))
        await session.execute(text("ALTER TABLE assets ADD COLUMN IF NOT EXISTS angel_token VARCHAR(32);"))
        await session.commit()
        print("Missing asset token columns successfully added to the 'assets' table!")

if __name__ == "__main__":
    asyncio.run(add_cols())
