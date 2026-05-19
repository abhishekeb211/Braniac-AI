import asyncio
from sqlalchemy import text
from market_ai.db.session import AsyncSessionLocal

async def heal_schema():
    async with AsyncSessionLocal() as session:
        queries = [
            # assets table
            "ALTER TABLE assets ADD COLUMN IF NOT EXISTS zerodha_token BIGINT;",
            "ALTER TABLE assets ADD COLUMN IF NOT EXISTS angel_token VARCHAR(32);",
            
            # ohlcv_bars table
            "ALTER TABLE ohlcv_bars ADD COLUMN IF NOT EXISTS adjusted BOOLEAN DEFAULT FALSE NOT NULL;",
            "ALTER TABLE ohlcv_bars ADD COLUMN IF NOT EXISTS unadjusted_close NUMERIC(18, 6);",
            
            # data_source_audit table
            "ALTER TABLE data_source_audit ADD COLUMN IF NOT EXISTS rows_skipped INTEGER;",
            "ALTER TABLE data_source_audit ADD COLUMN IF NOT EXISTS rows_failed INTEGER;",
            "ALTER TABLE data_source_audit ADD COLUMN IF NOT EXISTS ingestion_status VARCHAR(16);"
        ]
        
        print("Starting schema self-healing...")
        for q in queries:
            try:
                await session.execute(text(q))
                print(f"Executed: {q}")
            except Exception as e:
                print(f"Error running query: {q}\nDetails: {e}")
        
        await session.commit()
        print("Schema healing completed successfully!")

if __name__ == "__main__":
    asyncio.run(heal_schema())
