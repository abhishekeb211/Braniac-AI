"""
Script to create the initial administrative user.
Run from the root of the project:
python scripts/create_admin.py --username admin --password secret
"""

import argparse
import asyncio
import os
import sys

from market_ai.db.session import AsyncSessionLocal
from market_ai.db.models import User
from market_ai.security.auth import get_password_hash
from sqlalchemy import select

async def main():
    parser = argparse.ArgumentParser(description="Create an admin user")
    parser.add_argument("--username", required=False, default=os.getenv("ADMIN_USERNAME", "admin"), help="Username for the admin")
    parser.add_argument("--password", required=False, default=os.getenv("ADMIN_PASSWORD", "admin123"), help="Password for the admin")
    parser.add_argument("--email", required=False, default=os.getenv("ADMIN_EMAIL", "admin@stockai.local"), help="Email for the admin")
    args = parser.parse_args()

    async with AsyncSessionLocal() as db:
        result = await db.execute(select(User).where(User.username == args.username))
        existing_user = result.scalar_one_or_none()

        if existing_user:
            print(f"User {args.username} already exists.")
            sys.exit(1)

        new_user = User(
            username=args.username,
            email=args.email,
            hashed_password=get_password_hash(args.password),
            role="admin",
            is_active=True
        )
        db.add(new_user)
        await db.commit()
        print(f"Successfully created admin user: {args.username}")

if __name__ == "__main__":
    asyncio.run(main())
