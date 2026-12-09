from datetime import date, timedelta
from decimal import Decimal

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.redis_client import cache_client
from app.core.security import hash_password
from app.jobs.daily_scan import run_daily_scan
from app.models.collaboration import Collaboration
from app.models.followup import FollowUp
from app.models.user import User


@pytest.mark.asyncio
async def test_daily_scheduler_creates_drafts_and_respects_lock(db_session: AsyncSession):
    await cache_client.reset_for_tests()

    user = User(name="Priya Sharma", email="scan@example.com", password_hash=hash_password("Creator@2026"))
    db_session.add(user)
    await db_session.flush()

    ref_today = date(2027, 2, 1)
    collab = Collaboration(
        user_id=user.id,
        brand_name="Boat",
        agency_name="Chtrbox",
        contact_person="Rahul Sharma",
        contact_email="rahul@gmail.com",
        contact_phone="+919999999999",
        amount=Decimal("50000.00"),
        currency="INR",
        due_date=ref_today - timedelta(days=1),  # 1 day overdue -> SOFT
        status="ACTIVE",
    )
    db_session.add(collab)
    await db_session.commit()

    summary1 = await run_daily_scan(db_session, reference_date=ref_today)
    assert summary1.skipped_locked is False
    assert summary1.scanned == 1
    assert summary1.updated == 1
    assert summary1.drafts_created == 2  # EMAIL + WHATSAPP
    assert summary1.errors == 0

    followups = list((await db_session.execute(select(FollowUp))).scalars().all())
    assert len(followups) == 2
    assert {f.channel for f in followups} == {"EMAIL", "WHATSAPP"}
    assert all(f.tier == "SOFT" and f.status == "DRAFT" for f in followups)

    # Second run on same day is skipped by daily lock
    summary2 = await run_daily_scan(db_session, reference_date=ref_today)
    assert summary2.skipped_locked is True

    # Forced second run creates zero duplicate drafts due to live check + unique index
    summary3 = await run_daily_scan(db_session, reference_date=ref_today, force=True)
    assert summary3.drafts_created == 0
