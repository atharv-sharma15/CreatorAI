import math
from datetime import datetime, timezone
from decimal import Decimal
from typing import Any
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import AppError
from app.models.collaboration import Collaboration
from app.repositories.collaboration_repo import CollaborationRepository
from app.schemas.collaboration import CollaborationCreate, CollaborationUpdate
from app.schemas.common import PaginationMeta
from app.services.status_rules import (
    calculate_balance,
    calculate_overdue_days,
    calculate_paid_total,
    calculate_status,
    decimal_to_number,
)

ALLOWED_SORTS = {"due_date", "-due_date", "amount", "-amount", "created_at", "-created_at"}
ALLOWED_STATUSES = {"ACTIVE", "PAYMENT_PENDING", "OVERDUE", "PAID", "CANCELLED"}


def _iso_utc(dt: datetime | None) -> str | None:
    if dt is None:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


class CollaborationService:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db
        self.repo = CollaborationRepository(db)

    def _compute_fields(self, collab: Collaboration) -> tuple[Decimal, Decimal, str, int]:
        paid_total = calculate_paid_total(collab.payments)
        balance = calculate_balance(collab.amount, paid_total)
        computed_status = calculate_status(
            is_cancelled=(collab.status == "CANCELLED"),
            amount=collab.amount,
            paid_total=paid_total,
            due_date=collab.due_date,
        )
        overdue_days = calculate_overdue_days(computed_status, collab.due_date)
        return paid_total, balance, computed_status, overdue_days

    def serialize_summary(self, collab: Collaboration, *, include_contact: bool = True) -> dict[str, Any]:
        paid_total, balance, computed_status, overdue_days = self._compute_fields(collab)
        data: dict[str, Any] = {
            "id": str(collab.id),
            "brand_name": collab.brand_name,
            "agency_name": collab.agency_name,
            "contact_person": collab.contact_person,
            "contact_email": collab.contact_email,
            "contact_phone": collab.contact_phone,
            "amount": decimal_to_number(collab.amount),
            "currency": collab.currency,
            "paid_amount": decimal_to_number(paid_total),
            "balance": decimal_to_number(balance),
            "due_date": collab.due_date.isoformat(),
            "status": computed_status,
            "overdue_days": overdue_days,
            "followup_count": len(collab.followups) if collab.followups is not None else 0,
            "notes": collab.notes,
            "created_at": _iso_utc(collab.created_at),
        }
        if not include_contact:
            data.pop("notes", None)
        return data

    def serialize_detail(self, collab: Collaboration) -> dict[str, Any]:
        summary = self.serialize_summary(collab)
        summary["payments"] = [
            {
                "id": str(p.id),
                "amount": decimal_to_number(p.amount),
                "status": p.status,
                "paid_date": p.paid_date.isoformat(),
                "reference": p.reference,
                "created_at": _iso_utc(p.created_at),
            }
            for p in collab.payments
        ]
        summary["followups"] = [
            {
                "id": str(f.id),
                "collaboration_id": str(f.collaboration_id),
                "channel": f.channel,
                "tier": f.tier,
                "subject": f.subject,
                "generated_message": f.generated_message,
                "edited_message": f.edited_message,
                "status": f.status,
                "provider_message_id": f.provider_message_id,
                "error_message": f.error_message,
                "sent_at": _iso_utc(f.sent_at),
                "created_at": _iso_utc(f.created_at),
            }
            for f in collab.followups
        ]
        return summary

    async def get_owned_collaboration(
        self,
        collaboration_id: UUID,
        user_id: UUID,
        include_relations: bool = True,
    ) -> Collaboration:
        collab = await self.repo.get_by_id(collaboration_id, include_relations=include_relations)
        if collab is None:
            raise AppError("COLLAB_NOT_FOUND", "Collaboration not found.", status_code=404)
        if collab.user_id != user_id:
            raise AppError("FORBIDDEN", "You do not have access to this collaboration.", status_code=403)
        return collab

    async def create(self, user_id: UUID, payload: CollaborationCreate) -> dict[str, Any]:
        initial_status = calculate_status(
            is_cancelled=False,
            amount=payload.amount,
            paid_total=Decimal("0.00"),
            due_date=payload.due_date,
        )
        collab = Collaboration(
            user_id=user_id,
            brand_name=payload.brand_name,
            agency_name=payload.agency_name,
            contact_person=payload.contact_person,
            contact_email=str(payload.contact_email) if payload.contact_email else None,
            contact_phone=payload.contact_phone,
            amount=payload.amount,
            currency=payload.currency,
            due_date=payload.due_date,
            status=initial_status,
            notes=payload.notes,
        )
        await self.repo.create(collab)
        await self.db.commit()
        created = await self.repo.get_by_id(collab.id, include_relations=True)
        assert created is not None
        return self.serialize_summary(created)

    async def list_collaborations(
        self,
        user_id: UUID,
        *,
        page: int = 1,
        page_size: int = 20,
        status: str | None = None,
        search: str | None = None,
        sort: str = "due_date",
    ) -> tuple[list[dict[str, Any]], PaginationMeta]:
        if page < 1 or not (1 <= page_size <= 100):
            raise AppError("INVALID_INPUT", "Invalid pagination parameters.", status_code=400)
        if sort not in ALLOWED_SORTS:
            raise AppError("INVALID_INPUT", f"Invalid sort parameter '{sort}'.", status_code=400)
        if status is not None and status not in ALLOWED_STATUSES:
            raise AppError("INVALID_INPUT", f"Invalid status filter '{status}'.", status_code=400)

        sort_desc = sort.startswith("-")
        sort_field = sort.lstrip("-")
        collabs = await self.repo.list_for_user(
            user_id=user_id,
            search=search,
            sort_field=sort_field,
            sort_desc=sort_desc,
        )

        # Synchronize computed status on read and apply optional status filter
        dirty = False
        serialized: list[dict[str, Any]] = []
        for collab in collabs:
            _, _, computed_status, _ = self._compute_fields(collab)
            if collab.status != computed_status:
                collab.status = computed_status
                dirty = True
            if status is None or computed_status == status:
                serialized.append(self.serialize_summary(collab))

        if dirty:
            await self.db.commit()

        total_items = len(serialized)
        total_pages = math.ceil(total_items / page_size) if total_items > 0 else 0
        start = (page - 1) * page_size
        page_items = serialized[start : start + page_size]

        meta = PaginationMeta(
            page=page,
            page_size=page_size,
            total_items=total_items,
            total_pages=total_pages,
        )
        return page_items, meta

    async def get_one(self, user_id: UUID, collaboration_id: UUID) -> dict[str, Any]:
        collab = await self.get_owned_collaboration(collaboration_id, user_id, include_relations=True)
        _, _, computed_status, _ = self._compute_fields(collab)
        if collab.status != computed_status:
            collab.status = computed_status
            await self.db.commit()
        return self.serialize_detail(collab)

    async def update(self, user_id: UUID, collaboration_id: UUID, payload: CollaborationUpdate) -> dict[str, Any]:
        collab = await self.get_owned_collaboration(collaboration_id, user_id, include_relations=True)
        paid_total, _, current_status, _ = self._compute_fields(collab)

        if current_status == "PAID":
            raise AppError(
                "COLLAB_ALREADY_PAID",
                "Cannot update a collaboration that is already paid.",
                status_code=409,
            )

        updates = payload.model_dump(exclude_unset=True)
        requested_status = updates.pop("status", None)
        if requested_status is not None:
            if requested_status not in ("ACTIVE", "CANCELLED"):
                raise AppError(
                    "INVALID_STATUS_TRANSITION",
                    "Status can only be updated to ACTIVE or CANCELLED. Record a payment to mark as PAID.",
                    status_code=422,
                )

        if "amount" in updates and updates["amount"] is not None:
            if Decimal(str(updates["amount"])) < paid_total:
                raise AppError(
                    "VALIDATION_ERROR",
                    "Amount cannot be less than already recorded payments.",
                    status_code=422,
                    errors=[{"field": "amount", "message": f"Amount must be at least {decimal_to_number(paid_total)}."}],
                )

        for field_name, value in updates.items():
            if field_name == "contact_email" and value is not None:
                value = str(value)
            setattr(collab, field_name, value)

        is_cancelled = (
            requested_status == "CANCELLED"
            if requested_status is not None
            else (collab.status == "CANCELLED")
        )
        collab.status = calculate_status(
            is_cancelled=is_cancelled,
            amount=collab.amount,
            paid_total=paid_total,
            due_date=collab.due_date,
        )
        collab.updated_at = datetime.now(timezone.utc)

        await self.db.commit()
        refreshed = await self.repo.get_by_id(collab.id, include_relations=True)
        assert refreshed is not None
        return self.serialize_summary(refreshed)

    async def delete(self, user_id: UUID, collaboration_id: UUID) -> dict[str, Any]:
        collab = await self.get_owned_collaboration(collaboration_id, user_id, include_relations=False)
        collab.deleted_at = datetime.now(timezone.utc)
        await self.db.commit()
        return {"id": str(collab.id)}
