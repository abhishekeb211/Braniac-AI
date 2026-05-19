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
        print("Existing Tables in Database:")
        for t in tables:
            print(f" - {t}")
            # Get columns for each table
            col_res = await session.execute(text(f"""
                SELECT column_name, data_type 
                FROM information_schema.columns 
                WHERE table_name = '{t}' AND table_schema = 'public';
            """))
            for col in col_res.fetchall():
                print(f"   * {col[0]} ({col[1]})")

if __name__ == "__main__":
    asyncio.run(list_schema())
