from datetime import date, datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, Field, field_validator


class PaymentCreate(BaseModel):
    amount: Decimal = Field(..., gt=0, max_digits=12, decimal_places=2)
    paid_date: date | None = None
    reference: str | None = Field(default=None, max_length=120)

    @field_validator("reference")
    @classmethod
    def clean_reference(cls, v: str | None) -> str | None:
        if v is None:
            return None
        cleaned = v.strip()
        return cleaned or None


class PaymentResponse(BaseModel):
    id: UUID
    collaboration_id: UUID
    amount: float
    status: str
    paid_date: date
    reference: str | None = None
    created_at: datetime
