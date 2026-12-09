from decimal import Decimal
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.payment import Payment


class PaymentRepository:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def create(self, payment: Payment) -> Payment:
        self.db.add(payment)
        await self.db.flush()
        await self.db.refresh(payment)
        return payment

    async def get_by_id(self, payment_id: UUID) -> Payment | None:
        stmt = (
            select(Payment)
            .where(Payment.id == payment_id)
            .options(selectinload(Payment.collaboration))
        )
        result = await self.db.execute(stmt)
        return result.scalar_one_or_none()

    async def list_for_collaboration(
        self,
        collaboration_id: UUID,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[Payment], int]:
        count_stmt = select(func.count(Payment.id)).where(Payment.collaboration_id == collaboration_id)
        total = int((await self.db.execute(count_stmt)).scalar_one())

        stmt = (
            select(Payment)
            .where(Payment.collaboration_id == collaboration_id)
            .order_by(Payment.paid_date.desc(), Payment.created_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        items = list((await self.db.execute(stmt)).scalars().all())
        return items, total

    async def sum_paid_for_collaboration(self, collaboration_id: UUID) -> Decimal:
        stmt = select(func.coalesce(func.sum(Payment.amount), 0)).where(
            Payment.collaboration_id == collaboration_id,
            Payment.status == "PAID",
        )
        total = (await self.db.execute(stmt)).scalar_one()
        return Decimal(str(total))
