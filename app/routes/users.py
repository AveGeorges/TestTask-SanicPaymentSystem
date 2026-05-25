from sanic import Blueprint, response
from sqlalchemy.future import select

from app.database.db import AsyncSessionLocal
from app.models.models import Account, Payment
from app.schemas.schemas import AccountResponse, PaymentResponse, UserResponse
from app.utils.guards import authorized

user_bp = Blueprint("users", url_prefix="/users")


@user_bp.get("/me")
@authorized
async def get_me(request):
    user = request.ctx.user
    return response.json(UserResponse.model_validate(user).model_dump(mode="json"))


@user_bp.get("/me/accounts")
@authorized
async def get_my_accounts(request):
    user = request.ctx.user
    async with AsyncSessionLocal() as session:
        result = await session.execute(
            select(Account).filter(Account.user_id == user.id)
        )
        accounts = result.scalars().all()
        return response.json(
            [AccountResponse.model_validate(a).model_dump(mode="json") for a in accounts]
        )


@user_bp.get("/me/payments")
@authorized
async def get_my_payments(request):
    user = request.ctx.user
    async with AsyncSessionLocal() as session:
        result = await session.execute(
            select(Payment).filter(Payment.user_id == user.id)
        )
        payments = result.scalars().all()
        return response.json(
            [PaymentResponse.model_validate(p).model_dump(mode="json") for p in payments]
        )
