from functools import wraps
from typing import Callable

from sanic import Request, exceptions

from app.database.db import AsyncSessionLocal
from app.models.models import User
from app.utils.auth import decode_access_token


async def _authenticate(request: Request) -> User:
    auth_header = request.headers.get("Authorization")
    if not auth_header or not auth_header.startswith("Bearer "):
        raise exceptions.Unauthorized("Could not validate credentials")

    token = auth_header.split(" ", 1)[1]
    payload = decode_access_token(token)
    if payload is None:
        raise exceptions.Unauthorized("Could not validate credentials")

    raw_sub = payload.get("sub")
    if raw_sub is None:
        raise exceptions.Unauthorized("Could not validate credentials")

    try:
        user_id = int(raw_sub)
    except (TypeError, ValueError):
        raise exceptions.Unauthorized("Could not validate credentials")

    token_version = payload.get("tv")
    if not isinstance(token_version, int):
        raise exceptions.Unauthorized("Could not validate credentials")

    async with AsyncSessionLocal() as session:
        user = await session.get(User, user_id)
        if user is None:
            raise exceptions.Unauthorized("User not found")
        if user.token_version != token_version:
            raise exceptions.Unauthorized("Token has been revoked")
        return user


def authorized(handler: Callable) -> Callable:
    @wraps(handler)
    async def wrapper(request: Request, *args, **kwargs):
        request.ctx.user = await _authenticate(request)
        return await handler(request, *args, **kwargs)

    return wrapper


def admin_required(handler: Callable) -> Callable:
    @wraps(handler)
    async def wrapper(request: Request, *args, **kwargs):
        user = await _authenticate(request)
        if not user.is_admin:
            raise exceptions.Forbidden("Not enough permissions")
        request.ctx.user = user
        return await handler(request, *args, **kwargs)

    return wrapper
