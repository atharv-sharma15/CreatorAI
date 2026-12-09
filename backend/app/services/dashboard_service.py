from decimal import Decimal
from typing import Any
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.repositories.collaboration_repo import CollaborationRepository
from app.services.status_rules import (
    calculate_balance,
    calculate_paid_total,
    calculate_status,
    decimal_to_number,
)


class DashboardService:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db
        self.collab_repo = CollaborationRepository(db)

    async def get_summary(self, user_id: UUID) -> dict[str, Any]:
        collabs = await self.collab_repo.list_for_user(user_id=user_id)

        total_revenue = Decimal("0.00")
        pending_amount = Decimal("0.00")
        overdue_amount = Decimal("0.00")
        paid_amount = Decimal("0.00")

        dirty = False
        for collab in collabs:
            paid_total = calculate_paid_total(collab.payments)
            computed_status = calculate_status(
                is_cancelled=(collab.status == "CANCELLED"),
                amount=collab.amount,
                paid_total=paid_total,
                due_date=collab.due_date,
            )
            if collab.status != computed_status:
                collab.status = computed_status
                dirty = True

            if computed_status == "CANCELLED":
                continue

            balance = calculate_balance(collab.amount, paid_total)
            total_revenue += Decimal(str(collab.amount))
            paid_amount += paid_total

            if computed_status in ("ACTIVE", "PAYMENT_PENDING"):
                pending_amount += balance
            elif computed_status == "OVERDUE":
                overdue_amount += balance

        if dirty:
            await self.db.commit()

        return {
            "total_revenue": decimal_to_number(total_revenue),
            "pending_amount": decimal_to_number(pending_amount),
            "overdue_amount": decimal_to_number(overdue_amount),
            "paid_amount": decimal_to_number(paid_amount),
        }
