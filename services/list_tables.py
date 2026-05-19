import asyncio
from sqlalchemy import text
from market_ai.db.session import AsyncSessionLocal

async def list_schema():
    async with AsyncSessionLocal() as session:
        # Get all table names
        res = await session.execute(text("""
            SELECT table_name 
            FROM information_schema.tables 
            WHERE table_schema = 'public'
            ORDER BY table_name;
        """))
        tables = [r[0] for r in res.fetchall()]
        print("Existing Tables & Row Counts in Database:")
        for t in tables:
            count_res = await session.execute(text(f"SELECT COUNT(*) FROM {t}"))
            count = count_res.scalar()
            print(f" - {t}: {count} rows")
            
        print("\nAsset Symbols & Their OHLCV Bar Counts:")
        asset_res = await session.execute(text("SELECT id, internal_symbol FROM assets;"))
        for asset_id, symbol in asset_res.fetchall():
            bar_count = (await session.execute(text(f"SELECT COUNT(*) FROM ohlcv_bars WHERE asset_id = {asset_id}"))).scalar()
            print(f" - {symbol} (id={asset_id}): {bar_count} bars")

if __name__ == "__main__":
    asyncio.run(list_schema())
