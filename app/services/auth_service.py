import logging
from datetime import timedelta
from typing import Optional

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select

from app.config.settings import settings
from app.models.models import User
from app.utils.auth import (
    create_access_token,
    verify_dummy_password,
    verify_password,
)

logger = logging.getLogger("auth")


async def authenticate_user(
    db: AsyncSession, email: str, password: str
) -> Optional[User]:
    result = await db.execute(select(User).filter(User.email == email))
    user = result.scalars().first()

    if user is None:
        verify_dummy_password(password)
        return None

    if not verify_password(password, user.hashed_password):
        return None

    return user


def create_token_for_user(user: User) -> str:
    return create_access_token(
        data={
            "sub": str(user.id),
            "is_admin": user.is_admin,
            "tv": user.token_version,
        },
        expires_delta=timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES),
    )
