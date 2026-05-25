import asyncio
import os
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.orm import sessionmaker

from app.config.settings import settings
from app.models.models import Account, User
from app.utils.auth import get_password_hash

SEED_ADMIN_EMAIL = "admin@example.com"
SEED_USER_EMAIL = "user@example.com"


async def seed_data() -> None:
    if settings.is_production and os.getenv("ALLOW_SEED_IN_PRODUCTION") != "1":
        raise RuntimeError(
            "Refusing to seed default credentials in production. "
            "Set ALLOW_SEED_IN_PRODUCTION=1 if you really mean it."
        )

    engine = create_async_engine(settings.DATABASE_URL)
    AsyncSessionLocal = sessionmaker(
        engine, class_=AsyncSession, expire_on_commit=False
    )

    async with AsyncSessionLocal() as session:
        async with session.begin():
            existing = await session.execute(
                select(User.email).where(
                    User.email.in_([SEED_ADMIN_EMAIL, SEED_USER_EMAIL])
                )
            )
            found = existing.scalars().all()
            if found:
                print(
                    "Seed skipped: test users already exist "
                    f"({', '.join(found)}). "
                    "To re-seed from scratch: docker-compose down -v && "
                    "alembic upgrade head && python migrations/seed.py"
                )
                return

            admin = User(
                email=SEED_ADMIN_EMAIL,
                hashed_password=get_password_hash("admin123"),
                full_name="System Administrator",
                is_admin=True,
            )
            user = User(
                email=SEED_USER_EMAIL,
                hashed_password=get_password_hash("user123"),
                full_name="Test User",
                is_admin=False,
            )
            session.add_all([admin, user])
            await session.flush()

            session.add(
                Account(id=1, user_id=user.id, balance=Decimal("1000.00"))
            )

        print("Seed data created successfully!")


if __name__ == "__main__":
    asyncio.run(seed_data())
