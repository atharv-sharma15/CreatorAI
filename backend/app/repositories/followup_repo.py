from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.collaboration import Collaboration
from app.models.followup import FollowUp


class FollowUpRepository:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def create(self, followup: FollowUp) -> FollowUp:
        self.db.add(followup)
        await self.db.flush()
        await self.db.refresh(followup)
        return followup

    async def get_by_id(self, followup_id: UUID) -> FollowUp | None:
        stmt = (
            select(FollowUp)
            .where(FollowUp.id == followup_id)
            .options(selectinload(FollowUp.collaboration))
        )
        result = await self.db.execute(stmt)
        return result.scalar_one_or_none()

    async def get_live_for_key(
        self,
        collaboration_id: UUID,
        tier: str,
        channel: str,
    ) -> FollowUp | None:
        stmt = select(FollowUp).where(
            FollowUp.collaboration_id == collaboration_id,
            FollowUp.tier == tier,
            FollowUp.channel == channel,
            FollowUp.status.in_(("DRAFT", "SENT")),
        )
        result = await self.db.execute(stmt)
        return result.scalar_one_or_none()

    async def list_for_user(
        self,
        user_id: UUID,
        status: str | None = None,
        channel: str | None = None,
        tier: str | None = None,
        collaboration_id: UUID | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[FollowUp], int]:
        base = (
            select(FollowUp)
            .join(Collaboration, FollowUp.collaboration_id == Collaboration.id)
            .where(
                Collaboration.user_id == user_id,
                Collaboration.deleted_at.is_(None),
            )
            .options(selectinload(FollowUp.collaboration))
        )
        if status:
            base = base.where(FollowUp.status == status)
        if channel:
            base = base.where(FollowUp.channel == channel)
        if tier:
            base = base.where(FollowUp.tier == tier)
        if collaboration_id:
            base = base.where(FollowUp.collaboration_id == collaboration_id)

        count_stmt = select(func.count()).select_from(base.subquery())
        total = int((await self.db.execute(count_stmt)).scalar_one())

        stmt = (
            base.order_by(FollowUp.created_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        items = list((await self.db.execute(stmt)).scalars().all())
        return items, total
