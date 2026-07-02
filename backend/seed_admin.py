#!/usr/bin/env python3
"""CLI script to create the first admin user."""

import argparse
import asyncio

from sqlalchemy import select

from app.core.security import hash_password
from app.db.base import Base
from app.db.models.user import User
from app.db.session import async_engine, async_session_maker


async def seed_admin(username: str, email: str, password: str) -> None:
    async with async_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    async with async_session_maker() as session:
        result = await session.execute(select(User).where(User.username == username))
        existing = result.scalar_one_or_none()
        if existing:
            print(f"User '{username}' already exists.")
            return

        user = User(
            username=username,
            email=email,
            hashed_password=hash_password(password),
            role="admin",
            is_active=True,
        )
        session.add(user)
        await session.commit()
        print(f"Admin user '{username}' created successfully.")

    await async_engine.dispose()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Create an admin user.")
    parser.add_argument("--username", required=True)
    parser.add_argument("--email", required=True)
    parser.add_argument("--password", required=True)
    args = parser.parse_args()

    asyncio.run(seed_admin(args.username, args.email, args.password))
