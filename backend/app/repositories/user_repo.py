from uuid import UUID

from sqlalchemy import desc, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.collaboration import Collaboration
from app.models.user import User


class UserRepository:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def get_by_id(self, user_id: UUID) -> User | None:
        result = await self.db.execute(select(User).where(User.id == user_id))
        return result.scalar_one_or_none()

    async def get_by_email(self, email: str) -> User | None:
        result = await self.db.execute(select(User).where(User.email == email.lower()))
        return result.scalar_one_or_none()

    async def get_by_google_sub(self, google_sub: str) -> User | None:
        result = await self.db.execute(select(User).where(User.google_sub == google_sub))
        return result.scalar_one_or_none()

    async def list_all_with_deals(self, search: str | None = None) -> list[User]:
        stmt = (
            select(User)
            .options(
                selectinload(User.collaborations).selectinload(Collaboration.payments),
            )
            .order_by(desc(User.created_at))
            .execution_options(populate_existing=True)
        )
        if search:
            pattern = f"%{search.strip()}%"
            stmt = stmt.where(or_(User.name.ilike(pattern), User.email.ilike(pattern)))
        result = await self.db.execute(stmt)
        return list(result.scalars().all())

    async def create(
        self,
        name: str,
        email: str,
        password_hash: str | None = None,
        *,
        auth_provider: str = "local",
        google_sub: str | None = None,
        avatar_url: str | None = None,
        email_verified: bool = False,
        is_admin: bool = False,
    ) -> User:
        user = User(
            name=name,
            email=email.lower(),
            password_hash=password_hash,
            auth_provider=auth_provider,
            google_sub=google_sub,
            avatar_url=avatar_url,
            email_verified=email_verified,
            is_admin=is_admin,
            is_active=True,
        )
        self.db.add(user)
        await self.db.flush()
        await self.db.refresh(user)
        return user
