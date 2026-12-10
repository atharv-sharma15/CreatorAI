from uuid import UUID

from sqlalchemy import asc, desc, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.collaboration import Collaboration


class CollaborationRepository:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def create(self, collaboration: Collaboration) -> Collaboration:
        self.db.add(collaboration)
        await self.db.flush()
        await self.db.refresh(collaboration)
        return collaboration

    async def get_by_id(self, collaboration_id: UUID, include_relations: bool = False) -> Collaboration | None:
        stmt = select(Collaboration).where(
            Collaboration.id == collaboration_id,
            Collaboration.deleted_at.is_(None),
        )
        if include_relations:
            stmt = stmt.options(
                selectinload(Collaboration.payments),
                selectinload(Collaboration.followups),
            ).execution_options(populate_existing=True)
        result = await self.db.execute(stmt)
        return result.scalar_one_or_none()

    async def list_for_user(
        self,
        user_id: UUID,
        search: str | None = None,
        sort_field: str = "due_date",
        sort_desc: bool = False,
    ) -> list[Collaboration]:
        stmt = (
            select(Collaboration)
            .where(
                Collaboration.user_id == user_id,
                Collaboration.deleted_at.is_(None),
            )
            .options(
                selectinload(Collaboration.payments),
                selectinload(Collaboration.followups),
            )
        )
        if search:
            pattern = f"%{search.strip()}%"
            stmt = stmt.where(
                or_(
                    Collaboration.brand_name.ilike(pattern),
                    Collaboration.agency_name.ilike(pattern),
                    Collaboration.contact_person.ilike(pattern),
                )
            )
        sort_map = {
            "due_date": Collaboration.due_date,
            "amount": Collaboration.amount,
            "created_at": Collaboration.created_at,
        }
        col = sort_map[sort_field]
        stmt = stmt.order_by(desc(col) if sort_desc else asc(col), desc(Collaboration.created_at)).execution_options(
            populate_existing=True
        )
        result = await self.db.execute(stmt)
        return list(result.scalars().all())

    async def list_all_active_for_scan(self, user_id: UUID | None = None) -> list[Collaboration]:
        stmt = (
            select(Collaboration)
            .where(
                Collaboration.deleted_at.is_(None),
                Collaboration.status != "CANCELLED",
            )
            .options(
                selectinload(Collaboration.user),
                selectinload(Collaboration.payments),
                selectinload(Collaboration.followups),
            )
            .execution_options(populate_existing=True)
        )
        if user_id is not None:
            stmt = stmt.where(Collaboration.user_id == user_id)
        result = await self.db.execute(stmt)
        return list(result.scalars().all())

    async def count_for_user(self, user_id: UUID) -> int:
        stmt = select(func.count(Collaboration.id)).where(
            Collaboration.user_id == user_id,
            Collaboration.deleted_at.is_(None),
        )
        result = await self.db.execute(stmt)
        return int(result.scalar_one())
