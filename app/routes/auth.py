import logging

from pydantic import BaseModel, EmailStr, Field
from sanic import Blueprint, response
from sanic_ext import validate

from app.config.settings import settings
from app.database.db import AsyncSessionLocal
from app.services.auth_service import authenticate_user, create_token_for_user
from app.utils.guards import authorized
from app.utils.ratelimit import SlidingWindowLimiter, rate_limit

logger = logging.getLogger("auth")

auth_bp = Blueprint("auth", url_prefix="/auth")

_login_limiter = SlidingWindowLimiter(
    max_requests=settings.RATE_LIMIT_LOGIN_PER_MINUTE,
    window_seconds=60,
)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=72)


@auth_bp.post("/login")
@rate_limit(_login_limiter)
@validate(json=LoginRequest)
async def login(request, body: LoginRequest):
    async with AsyncSessionLocal() as session:
        user = await authenticate_user(session, body.email, body.password)
        if not user:
            logger.warning("Failed login attempt for %r from %s", body.email, request.ip)
            return response.json(
                {"error": "Incorrect email or password"}, status=401
            )

        access_token = create_token_for_user(user)
        logger.info("Successful login for user_id=%s", user.id)
        return response.json(
            {"access_token": access_token, "token_type": "bearer"}
        )


@auth_bp.post("/logout")
@authorized
async def logout(request):
    """Инкрементирует token_version → все ранее выданные токены становятся невалидными."""
    user = request.ctx.user
    async with AsyncSessionLocal() as session:
        async with session.begin():
            db_user = await session.get(type(user), user.id)
            if db_user is not None:
                db_user.token_version = (db_user.token_version or 0) + 1
        logger.info("Logout for user_id=%s", user.id)
    return response.json({"status": "logged_out"})
