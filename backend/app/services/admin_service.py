import math
from datetime import datetime, timezone
from decimal import Decimal
from typing import Any
from uuid import UUID

from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.config import get_settings
from app.core.errors import AppError
from app.integrations.ai_client import AIClient
from app.integrations.email_client import EmailClient
from app.integrations.whatsapp_client import WhatsAppClient
from app.models.collaboration import Collaboration
from app.models.followup import FollowUp
from app.models.user import User
from app.repositories.user_repo import UserRepository
from app.schemas.common import PaginationMeta
from app.services.status_rules import (
    calculate_balance,
    calculate_overdue_days,
    calculate_paid_total,
    calculate_status,
    decimal_to_number,
)


def _iso_utc(dt: datetime | None) -> str | None:
    if dt is None:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


class AdminService:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db
        self.user_repo = UserRepository(db)

    async def get_overview(self) -> dict[str, Any]:
        users = await self.user_repo.list_all_with_deals()
        total_users = len(users)
        active_users = sum(1 for u in users if u.is_active)
        admin_users = sum(1 for u in users if u.is_admin)

        collab_stmt = (
            select(Collaboration)
            .where(Collaboration.deleted_at.is_(None))
            .options(selectinload(Collaboration.payments))
            .execution_options(populate_existing=True)
        )
        collabs = list((await self.db.execute(collab_stmt)).scalars().all())

        total_deals = 0
        overdue_deals = 0
        paid_deals = 0
        total_revenue = Decimal("0.00")
        total_paid = Decimal("0.00")
        total_overdue = Decimal("0.00")
        total_pending = Decimal("0.00")

        for c in collabs:
            paid_total = calculate_paid_total(c.payments)
            status = calculate_status(
                is_cancelled=(c.status == "CANCELLED"),
                amount=c.amount,
                paid_total=paid_total,
                due_date=c.due_date,
            )
            if status == "CANCELLED":
                continue
            total_deals += 1
            bal = calculate_balance(c.amount, paid_total)
            total_revenue += Decimal(str(c.amount))
            total_paid += paid_total
            if status == "OVERDUE":
                overdue_deals += 1
                total_overdue += bal
            elif status == "PAID":
                paid_deals += 1
            else:
                total_pending += bal

        followup_stmt = select(FollowUp)
        followups = list((await self.db.execute(followup_stmt)).scalars().all())
        draft_count = sum(1 for f in followups if f.status == "DRAFT")
        sent_count = sum(1 for f in followups if f.status == "SENT")
        failed_count = sum(1 for f in followups if f.status == "FAILED")

        settings = get_settings()
        email_mode = (
            "resend"
            if settings.RESEND_API_KEY
            else "smtp"
            if (settings.SMTP_HOST and settings.SMTP_USER and settings.SMTP_PASSWORD)
            else "mock"
            if settings.DEV_MOCK_PROVIDERS
            else "unconfigured"
        )

        return {
            "metrics": {
                "total_users": total_users,
                "active_users": active_users,
                "admin_users": admin_users,
                "total_deals": total_deals,
                "overdue_deals": overdue_deals,
                "paid_deals": paid_deals,
                "total_revenue": decimal_to_number(total_revenue),
                "paid_amount": decimal_to_number(total_paid),
                "pending_amount": decimal_to_number(total_pending),
                "overdue_amount": decimal_to_number(total_overdue),
                "followups_draft": draft_count,
                "followups_sent": sent_count,
                "followups_failed": failed_count,
            },
            "system": {
                "environment": settings.ENVIRONMENT,
                "ai": AIClient.get_status(),
                "whatsapp": WhatsAppClient.get_status(),
                "email": {
                    "active_provider": email_mode,
                    "live_enabled": EmailClient.is_live_configured(),
                },
                "google_auth": {
                    "enabled": bool(settings.GOOGLE_CLIENT_ID),
                    "otp_required": settings.OTP_REQUIRED_ON_GOOGLE_LOGIN,
                },
            },
        }

    async def list_users(
        self,
        *,
        search: str | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[dict[str, Any]], PaginationMeta]:
        if page < 1 or not (1 <= page_size <= 100):
            raise AppError("INVALID_INPUT", "Invalid pagination parameters.", status_code=400)

        users = await self.user_repo.list_all_with_deals(search=search)
        total_items = len(users)
        total_pages = math.ceil(total_items / page_size) if total_items > 0 else 0
        start = (page - 1) * page_size
        page_users = users[start : start + page_size]

        rows: list[dict[str, Any]] = []
        for u in page_users:
            active_deals = [c for c in u.collaborations if c.deleted_at is None and c.status != "CANCELLED"]
            tracked = sum((Decimal(str(c.amount)) for c in active_deals), Decimal("0.00"))
            collected = sum((calculate_paid_total(c.payments) for c in active_deals), Decimal("0.00"))
            rows.append(
                {
                    "id": str(u.id),
                    "name": u.name,
                    "email": u.email,
                    "phone": u.phone,
                    "upi_id": u.upi_id,
                    "auth_provider": u.auth_provider,
                    "email_verified": bool(u.email_verified),
                    "is_admin": bool(u.is_admin),
                    "is_active": bool(u.is_active),
                    "deal_count": len(active_deals),
                    "total_revenue": decimal_to_number(tracked),
                    "paid_amount": decimal_to_number(collected),
                    "created_at": _iso_utc(u.created_at),
                }
            )

        meta = PaginationMeta(
            page=page,
            page_size=page_size,
            total_items=total_items,
            total_pages=total_pages,
        )
        return rows, meta

    async def update_user(
        self,
        *,
        admin_user: User,
        target_user_id: UUID,
        is_active: bool | None = None,
        is_admin: bool | None = None,
    ) -> dict[str, Any]:
        target = await self.user_repo.get_by_id(target_user_id)
        if target is None:
            raise AppError("USER_NOT_FOUND", "User not found.", status_code=404)

        if target.id == admin_user.id:
            if is_active is False:
                raise AppError("INVALID_INPUT", "You cannot disable your own admin account.", status_code=400)
            if is_admin is False:
                raise AppError("INVALID_INPUT", "You cannot remove your own admin role.", status_code=400)

        if is_active is not None:
            target.is_active = is_active
        if is_admin is not None:
            target.is_admin = is_admin
        target.updated_at = datetime.now(timezone.utc)
        await self.db.commit()
        await self.db.refresh(target)

        return {
            "id": str(target.id),
            "name": target.name,
            "email": target.email,
            "is_admin": bool(target.is_admin),
            "is_active": bool(target.is_active),
        }

    async def list_collaborations(
        self,
        *,
        status_filter: str | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[dict[str, Any]], PaginationMeta]:
        if page < 1 or not (1 <= page_size <= 100):
            raise AppError("INVALID_INPUT", "Invalid pagination parameters.", status_code=400)

        stmt = (
            select(Collaboration)
            .where(Collaboration.deleted_at.is_(None))
            .options(
                selectinload(Collaboration.user),
                selectinload(Collaboration.payments),
            )
            .order_by(desc(Collaboration.created_at))
            .execution_options(populate_existing=True)
        )
        collabs = list((await self.db.execute(stmt)).scalars().all())

        serialized: list[dict[str, Any]] = []
        for c in collabs:
            paid_total = calculate_paid_total(c.payments)
            bal = calculate_balance(c.amount, paid_total)
            computed_status = calculate_status(
                is_cancelled=(c.status == "CANCELLED"),
                amount=c.amount,
                paid_total=paid_total,
                due_date=c.due_date,
            )
            if status_filter and computed_status != status_filter:
                continue
            serialized.append(
                {
                    "id": str(c.id),
                    "brand_name": c.brand_name,
                    "agency_name": c.agency_name,
                    "creator_name": c.user.name if c.user else "Unknown",
                    "creator_email": c.user.email if c.user else None,
                    "amount": decimal_to_number(c.amount),
                    "paid_amount": decimal_to_number(paid_total),
                    "balance": decimal_to_number(bal),
                    "due_date": c.due_date.isoformat(),
                    "status": computed_status,
                    "overdue_days": calculate_overdue_days(computed_status, c.due_date),
                    "created_at": _iso_utc(c.created_at),
                }
            )

        total_items = len(serialized)
        total_pages = math.ceil(total_items / page_size) if total_items > 0 else 0
        start = (page - 1) * page_size
        meta = PaginationMeta(
            page=page,
            page_size=page_size,
            total_items=total_items,
            total_pages=total_pages,
        )
        return serialized[start : start + page_size], meta
