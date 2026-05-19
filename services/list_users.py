import asyncio
from sqlalchemy import select
from market_ai.db.session import AsyncSessionLocal
from market_ai.db.models import User

async def list_users():
    async with AsyncSessionLocal() as session:
        result = await session.execute(select(User))
        users = result.scalars().all()
        print(f"Total users found: {len(users)}")
        for u in users:
            print(f"ID: {u.id}, Username: {u.username}, Role: {u.role}, Active: {u.is_active}")

if __name__ == "__main__":
    asyncio.run(list_users())
