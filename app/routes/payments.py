import hashlib
import hmac
import logging
from decimal import Decimal

from sanic import Blueprint, response
from sanic_ext import validate
from sqlalchemy import update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.future import select

from app.config.settings import settings
from app.database.db import AsyncSessionLocal
from app.models.models import Account, Payment, User
from app.schemas.schemas import WebhookPayload
from app.utils.ratelimit import SlidingWindowLimiter, rate_limit

logger = logging.getLogger("payments")

payments_bp = Blueprint("payments", url_prefix="/payments")

_webhook_limiter = SlidingWindowLimiter(
    max_requests=settings.RATE_LIMIT_WEBHOOK_PER_MINUTE,
    window_seconds=60,
)


def _build_signed_message(payload: WebhookPayload) -> bytes:
    """Канонизация payload в bytes для подписи."""
    data = payload.model_dump(exclude={"signature"})
    parts = [f"{k}={data[k]}" for k in sorted(data.keys())]
    return "|".join(parts).encode("utf-8")


def verify_webhook_signature(payload: WebhookPayload) -> bool:
    expected = hmac.new(
        settings.WEBHOOK_SECRET_KEY.encode(),
        _build_signed_message(payload),
        hashlib.sha256,
    ).hexdigest()
    return hmac.compare_digest(expected, payload.signature)


@payments_bp.post("/webhook")
@rate_limit(_webhook_limiter)
@validate(json=WebhookPayload)
async def payment_webhook(request, body: WebhookPayload):
    if not verify_webhook_signature(body):
        logger.warning(
            "Invalid webhook signature from %s (transaction_id=%s)",
            request.ip,
            body.transaction_id,
        )
        return response.json({"error": "Invalid signature"}, status=400)

    amount: Decimal = body.amount

    try:
        async with AsyncSessionLocal() as session:
            async with session.begin():
                existing_tx = await session.execute(
                    select(Payment.id).filter(
                        Payment.transaction_id == body.transaction_id
                    )
                )
                if existing_tx.scalar() is not None:
                    return response.json(
                        {"status": "already_processed"}, status=200
                    )

                user = await session.get(User, body.user_id)
                if user is None:
                    return response.json(
                        {"error": "User not found"}, status=404
                    )

                account = await session.get(
                    Account, body.account_id, with_for_update=True
                )

                if account is None:
                    account = Account(
                        id=body.account_id,
                        user_id=body.user_id,
                        balance=Decimal("0"),
                    )
                    session.add(account)
                elif account.user_id != body.user_id:
                    logger.warning(
                        "Webhook account/user mismatch: account_id=%s belongs to %s, payload user_id=%s",
                        body.account_id,
                        account.user_id,
                        body.user_id,
                    )
                    return response.json(
                        {"error": "Account does not belong to user"}, status=400
                    )

                session.add(
                    Payment(
                        transaction_id=body.transaction_id,
                        amount=amount,
                        user_id=body.user_id,
                        account_id=body.account_id,
                    )
                )

                await session.execute(
                    update(Account)
                    .where(Account.id == body.account_id)
                    .values(balance=Account.balance + amount)
                )
    except IntegrityError:
        return response.json({"status": "already_processed"}, status=200)

    logger.info(
        "Payment processed: transaction_id=%s amount=%s account_id=%s",
        body.transaction_id,
        amount,
        body.account_id,
    )
    return response.json({"status": "success"})
