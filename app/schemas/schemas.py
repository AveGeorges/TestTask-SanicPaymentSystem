from datetime import datetime
from decimal import Decimal
from typing import List, Optional

from pydantic import BaseModel, ConfigDict, EmailStr, Field


PASSWORD_MIN = 8
PASSWORD_MAX = 72

NAME_MAX = 255
TX_ID_MAX = 64

MoneyAmount = Decimal


class UserBase(BaseModel):
    email: EmailStr
    full_name: Optional[str] = Field(default=None, max_length=NAME_MAX)


class UserCreate(UserBase):
    password: str = Field(min_length=PASSWORD_MIN, max_length=PASSWORD_MAX)


class UserUpdate(BaseModel):
    email: Optional[EmailStr] = None
    full_name: Optional[str] = Field(default=None, max_length=NAME_MAX)
    password: Optional[str] = Field(
        default=None, min_length=PASSWORD_MIN, max_length=PASSWORD_MAX
    )


class UserResponse(UserBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    is_admin: bool
    created_at: datetime


class AccountBase(BaseModel):
    balance: MoneyAmount = Decimal("0")


class AccountResponse(AccountBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int


class UserWithAccountsResponse(UserResponse):
    accounts: List[AccountResponse] = []


class PaymentBase(BaseModel):
    transaction_id: str = Field(min_length=1, max_length=TX_ID_MAX)
    amount: MoneyAmount = Field(gt=Decimal("0"), le=Decimal("10000000000"))


class PaymentResponse(PaymentBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    account_id: int
    created_at: datetime


class WebhookPayload(BaseModel):
    transaction_id: str = Field(min_length=1, max_length=TX_ID_MAX)
    account_id: int = Field(gt=0)
    user_id: int = Field(gt=0)
    amount: MoneyAmount = Field(gt=Decimal("0"), le=Decimal("10000000000"))
    signature: str = Field(min_length=64, max_length=64)


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"


class TokenData(BaseModel):
    user_id: int
    is_admin: bool = False
    token_version: int = 0
