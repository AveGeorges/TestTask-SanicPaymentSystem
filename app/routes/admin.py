import logging

from sanic import Blueprint, response
from sanic_ext import validate
from sqlalchemy import update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.future import select
from sqlalchemy.orm import selectinload

from app.database.db import AsyncSessionLocal
from app.models.models import User
from app.schemas.schemas import (
    UserCreate,
    UserResponse,
    UserUpdate,
    UserWithAccountsResponse,
)
from app.utils.auth import get_password_hash
from app.utils.guards import admin_required

logger = logging.getLogger("admin")

admin_bp = Blueprint("admin", url_prefix="/admin")


@admin_bp.get("/me")
@admin_required
async def get_admin_me(request):
    admin = request.ctx.user
    return response.json(UserResponse.model_validate(admin).model_dump(mode="json"))


@admin_bp.post("/users")
@admin_required
@validate(json=UserCreate)
async def create_user(request, body: UserCreate):
    try:
        async with AsyncSessionLocal() as session:
            async with session.begin():
                new_user = User(
                    email=body.email,
                    hashed_password=get_password_hash(body.password),
                    full_name=body.full_name,
                )
                session.add(new_user)

            await session.refresh(new_user)
            actor = request.ctx.user
            logger.info(
                "Admin user_id=%s created user_id=%s", actor.id, new_user.id
            )
            return response.json(
                UserResponse.model_validate(new_user).model_dump(mode="json"),
                status=201,
            )
    except IntegrityError:
        return response.json({"error": "User already exists"}, status=409)


@admin_bp.patch("/users/<user_id:int>")
@admin_required
@validate(json=UserUpdate)
async def update_user(request, user_id: int, body: UserUpdate):
    update_data = body.model_dump(exclude_unset=True)

    password_changed = "password" in update_data
    if password_changed:
        update_data["hashed_password"] = get_password_hash(update_data.pop("password"))

    if not update_data:
        return response.json({"error": "No data to update"}, status=400)

    if password_changed:
        update_data["token_version"] = User.token_version + 1

    try:
        async with AsyncSessionLocal() as session:
            async with session.begin():
                result = await session.execute(
                    update(User).where(User.id == user_id).values(**update_data)
                )
                if result.rowcount == 0:
                    return response.json({"error": "User not found"}, status=404)

        actor = request.ctx.user
        logger.info(
            "Admin user_id=%s updated user_id=%s (fields=%s, password_changed=%s)",
            actor.id,
            user_id,
            list(update_data.keys()),
            password_changed,
        )
        return response.json({"status": "updated"})
    except IntegrityError:
        return response.json(
            {"error": "Email already taken by another user"}, status=409
        )


@admin_bp.delete("/users/<user_id:int>")
@admin_required
async def delete_user(request, user_id: int):
    async with AsyncSessionLocal() as session:
        async with session.begin():
            user = await session.get(User, user_id)
            if user is None:
                return response.json({"error": "User not found"}, status=404)
            await session.delete(user)

    actor = request.ctx.user
    logger.info("Admin user_id=%s deleted user_id=%s", actor.id, user_id)
    return response.json({"status": "deleted"})


@admin_bp.get("/users")
@admin_required
async def list_users(request):
    async with AsyncSessionLocal() as session:
        result = await session.execute(
            select(User).options(selectinload(User.accounts))
        )
        users = result.scalars().all()
        return response.json(
            [
                UserWithAccountsResponse.model_validate(u).model_dump(mode="json")
                for u in users
            ]
        )
