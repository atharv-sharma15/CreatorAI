import math
from datetime import datetime, timezone
from decimal import Decimal
from typing import Any
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import AppError
from app.models.payment import Payment
from app.repositories.collaboration_repo import CollaborationRepository
from app.repositories.payment_repo import PaymentRepository
from app.schemas.common import PaginationMeta
from app.schemas.payment import PaymentCreate
from app.services.status_rules import (
    calculate_balance,
    calculate_paid_total,
    calculate_status,
    decimal_to_number,
    today_ist,
)


def _iso_utc(dt: datetime) -> str:
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


class PaymentService:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db
        self.collab_repo = CollaborationRepository(db)
        self.payment_repo = PaymentRepository(db)

    async def record_payment(
        self,
        user_id: UUID,
        collaboration_id: UUID,
        payload: PaymentCreate,
    ) -> dict[str, Any]:
        collab = await self.collab_repo.get_by_id(collaboration_id, include_relations=True)
        if collab is None:
            raise AppError("COLLAB_NOT_FOUND", "Collaboration not found.", status_code=404)
        if collab.user_id != user_id:
            raise AppError("FORBIDDEN", "You do not have access to this collaboration.", status_code=403)

        paid_total = calculate_paid_total(collab.payments)
        balance = calculate_balance(collab.amount, paid_total)
        current_status = calculate_status(
            is_cancelled=(collab.status == "CANCELLED"),
            amount=collab.amount,
            paid_total=paid_total,
            due_date=collab.due_date,
        )

        if current_status == "CANCELLED":
            raise AppError("COLLAB_CANCELLED", "Cannot record a payment on a cancelled collaboration.", status_code=409)
        if current_status == "PAID" or balance <= Decimal("0.00"):
            raise AppError("COLLAB_ALREADY_PAID", "Collaboration is already fully paid.", status_code=409)

        today = today_ist()
        paid_date = payload.paid_date or today
        if paid_date > today:
            raise AppError(
                "VALIDATION_ERROR",
                "One or more fields are invalid.",
                status_code=422,
                errors=[{"field": "paid_date", "message": "Payment date cannot be in the future."}],
            )

        if payload.amount > balance:
            bal_num = decimal_to_number(balance)
            raise AppError(
                "PAYMENT_EXCEEDS_BALANCE",
                f"Payment exceeds outstanding balance of {bal_num}.",
                status_code=409,
                errors=[{"field": "amount", "message": f"Maximum allowed is {bal_num}."}],
            )

        payment = Payment(
            collaboration_id=collab.id,
            amount=payload.amount,
            status="PAID",
            paid_date=paid_date,
            reference=payload.reference,
        )
        await self.payment_repo.create(payment)

        new_paid_total = (paid_total + payload.amount).quantize(Decimal("0.01"))
        new_balance = calculate_balance(collab.amount, new_paid_total)
        new_status = calculate_status(
            is_cancelled=False,
            amount=collab.amount,
            paid_total=new_paid_total,
            due_date=collab.due_date,
        )
        collab.status = new_status
        collab.updated_at = datetime.now(timezone.utc)

        await self.db.commit()

        return {
            "payment": {
                "id": str(payment.id),
                "collaboration_id": str(payment.collaboration_id),
                "amount": decimal_to_number(payment.amount),
                "status": payment.status,
                "paid_date": payment.paid_date.isoformat(),
                "reference": payment.reference,
                "created_at": _iso_utc(payment.created_at),
            },
            "collaboration": {
                "id": str(collab.id),
                "amount": decimal_to_number(collab.amount),
                "paid_amount": decimal_to_number(new_paid_total),
                "balance": decimal_to_number(new_balance),
                "status": new_status,
            },
        }

    async def list_payments(
        self,
        user_id: UUID,
        collaboration_id: UUID,
        *,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[dict[str, Any]], PaginationMeta]:
        if page < 1 or not (1 <= page_size <= 100):
            raise AppError("INVALID_INPUT", "Invalid pagination parameters.", status_code=400)

        collab = await self.collab_repo.get_by_id(collaboration_id, include_relations=False)
        if collab is None:
            raise AppError("COLLAB_NOT_FOUND", "Collaboration not found.", status_code=404)
        if collab.user_id != user_id:
            raise AppError("FORBIDDEN", "You do not have access to this collaboration.", status_code=403)

        items, total = await self.payment_repo.list_for_collaboration(
            collaboration_id=collaboration_id,
            page=page,
            page_size=page_size,
        )
        data = [
            {
                "id": str(p.id),
                "amount": decimal_to_number(p.amount),
                "status": p.status,
                "paid_date": p.paid_date.isoformat(),
                "reference": p.reference,
                "created_at": _iso_utc(p.created_at),
            }
            for p in items
        ]
        meta = PaginationMeta(
            page=page,
            page_size=page_size,
            total_items=total,
            total_pages=math.ceil(total / page_size) if total > 0 else 0,
        )
        return data, meta

    async def reverse_payment(self, user_id: UUID, payment_id: UUID) -> dict[str, Any]:
        payment = await self.payment_repo.get_by_id(payment_id)
        if payment is None or payment.collaboration is None or payment.collaboration.deleted_at is not None:
            raise AppError("PAYMENT_NOT_FOUND", "Payment not found.", status_code=404)
        if payment.collaboration.user_id != user_id:
            raise AppError("FORBIDDEN", "You do not have access to this payment.", status_code=403)

        payment.status = "REVERSED"
        await self.db.flush()

        collab = await self.collab_repo.get_by_id(payment.collaboration_id, include_relations=True)
        assert collab is not None
        paid_total = calculate_paid_total(collab.payments)
        new_status = calculate_status(
            is_cancelled=(collab.status == "CANCELLED"),
            amount=collab.amount,
            paid_total=paid_total,
            due_date=collab.due_date,
        )
        collab.status = new_status
        collab.updated_at = datetime.now(timezone.utc)
        await self.db.commit()

        return {
            "id": str(payment.id),
            "status": "REVERSED",
            "collaboration_id": str(collab.id),
            "collaboration_status": new_status,
        }
