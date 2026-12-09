import re
from datetime import date, datetime
from decimal import Decimal
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, EmailStr, Field, field_validator

PHONE_RE = re.compile(r"^\+?\d{8,20}$")
CURRENCY_RE = re.compile(r"^[A-Za-z]{3}$")

CollaborationStatus = Literal["ACTIVE", "PAYMENT_PENDING", "OVERDUE", "PAID", "CANCELLED"]


def _validate_phone(v: str | None) -> str | None:
    if v is None or v == "":
        return None
    cleaned = v.strip().replace(" ", "").replace("-", "")
    if not (8 <= len(cleaned) <= 20) or not PHONE_RE.match(cleaned):
        raise ValueError("Enter a valid phone number.")
    return cleaned


def _validate_currency(v: str) -> str:
    cleaned = v.strip().upper()
    if not CURRENCY_RE.match(cleaned):
        raise ValueError("Currency must be a 3-letter code.")
    return cleaned


class CollaborationCreate(BaseModel):
    brand_name: str = Field(..., min_length=1, max_length=120)
    agency_name: str | None = Field(default=None, max_length=120)
    contact_person: str = Field(..., min_length=1, max_length=100)
    contact_email: EmailStr | None = Field(default=None, max_length=255)
    contact_phone: str | None = Field(default=None, max_length=20)
    amount: Decimal = Field(..., gt=0, max_digits=12, decimal_places=2)
    currency: str = Field(default="INR", min_length=3, max_length=3)
    due_date: date
    notes: str | None = Field(default=None, max_length=2000)

    @field_validator("brand_name", "contact_person")
    @classmethod
    def non_empty(cls, v: str) -> str:
        cleaned = v.strip()
        if not cleaned:
            raise ValueError("Field cannot be empty.")
        return cleaned

    @field_validator("agency_name", "notes")
    @classmethod
    def optional_strip(cls, v: str | None) -> str | None:
        if v is None:
            return None
        cleaned = v.strip()
        return cleaned or None

    @field_validator("contact_email", mode="before")
    @classmethod
    def empty_email_to_none(cls, v: object) -> object:
        if isinstance(v, str) and not v.strip():
            return None
        return v

    @field_validator("contact_phone")
    @classmethod
    def validate_phone(cls, v: str | None) -> str | None:
        return _validate_phone(v)

    @field_validator("currency")
    @classmethod
    def validate_currency(cls, v: str) -> str:
        return _validate_currency(v)


class CollaborationUpdate(BaseModel):
    brand_name: str | None = Field(default=None, min_length=1, max_length=120)
    agency_name: str | None = Field(default=None, max_length=120)
    contact_person: str | None = Field(default=None, min_length=1, max_length=100)
    contact_email: EmailStr | None = Field(default=None, max_length=255)
    contact_phone: str | None = Field(default=None, max_length=20)
    amount: Decimal | None = Field(default=None, gt=0, max_digits=12, decimal_places=2)
    currency: str | None = Field(default=None, min_length=3, max_length=3)
    due_date: date | None = None
    notes: str | None = Field(default=None, max_length=2000)
    status: str | None = None

    @field_validator("contact_email", mode="before")
    @classmethod
    def empty_email_to_none(cls, v: object) -> object:
        if isinstance(v, str) and not v.strip():
            return None
        return v

    @field_validator("contact_phone")
    @classmethod
    def validate_phone(cls, v: str | None) -> str | None:
        return _validate_phone(v)

    @field_validator("currency")
    @classmethod
    def validate_currency(cls, v: str | None) -> str | None:
        if v is None:
            return None
        return _validate_currency(v)


class CollaborationSummary(BaseModel):
    id: UUID
    brand_name: str
    agency_name: str | None = None
    contact_person: str
    contact_email: str | None = None
    contact_phone: str | None = None
    amount: float
    currency: str
    paid_amount: float
    balance: float
    due_date: date
    status: CollaborationStatus
    overdue_days: int
    followup_count: int = 0
    notes: str | None = None
    created_at: datetime
