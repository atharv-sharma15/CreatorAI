import argparse
import asyncio
import logging
import time
from dataclasses import dataclass
from datetime import date, datetime, timezone
from uuid import UUID

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.followup_agent import FollowUpAgent
from app.core.config import get_settings
from app.core.logging import setup_logging
from app.core.redis_client import cache_client
from app.db.session import AsyncSessionLocal
from app.models.followup import FollowUp
from app.repositories.collaboration_repo import CollaborationRepository
from app.repositories.followup_repo import FollowUpRepository
from app.services.status_rules import (
    calculate_balance,
    calculate_overdue_days,
    calculate_paid_total,
    calculate_status,
    decimal_to_number,
    select_tier_for_dates,
    today_ist,
)

logger = logging.getLogger(__name__)


@dataclass
class ScanSummary:
    scanned: int = 0
    updated: int = 0
    drafts_created: int = 0
    errors: int = 0
    skipped_locked: bool = False
    duration_seconds: float = 0.0


async def run_daily_scan(
    db: AsyncSession | None = None,
    *,
    reference_date: date | None = None,
    force: bool = False,
    agent: FollowUpAgent | None = None,
    user_id: UUID | None = None,
) -> ScanSummary:
    started = time.perf_counter()
    summary = ScanSummary()
    ref_today = reference_date or today_ist()
    lock_key = f"scheduler:daily_scan:{ref_today.isoformat()}"

    if not force:
        acquired = await cache_client.set(lock_key, "1", ex=86400, nx=True)
        if not acquired:
            logger.info("Daily scan already ran or is locked for %s; skipping", ref_today.isoformat())
            summary.skipped_locked = True
            summary.duration_seconds = round(time.perf_counter() - started, 3)
            return summary

    followup_agent = agent or FollowUpAgent()
    owns_session = db is None
    session = AsyncSessionLocal() if owns_session else db

    try:
        collab_repo = CollaborationRepository(session)
        followup_repo = FollowUpRepository(session)
        collaborations = await collab_repo.list_all_active_for_scan(user_id=user_id)

        for collab in collaborations:
            summary.scanned += 1
            try:
                paid_total = calculate_paid_total(collab.payments)
                balance = calculate_balance(collab.amount, paid_total)
                new_status = calculate_status(
                    is_cancelled=False,
                    amount=collab.amount,
                    paid_total=paid_total,
                    due_date=collab.due_date,
                    today=ref_today,
                )

                if collab.status != new_status:
                    collab.status = new_status
                    collab.updated_at = datetime.now(timezone.utc)
                    summary.updated += 1

                if new_status in ("PAID", "ACTIVE"):
                    await session.commit()
                    continue

                tier = select_tier_for_dates(collab.due_date, today=ref_today)
                if tier is None:
                    await session.commit()
                    continue

                channels: list[str] = []
                if collab.contact_email:
                    channels.append("EMAIL")
                if collab.contact_phone:
                    channels.append("WHATSAPP")

                overdue_days = calculate_overdue_days(new_status, collab.due_date, today=ref_today)
                creator_name = collab.user.name if collab.user else "Creator"

                for channel in channels:
                    existing = await followup_repo.get_live_for_key(collab.id, tier, channel)
                    if existing is not None:
                        continue

                    context = {
                        "tier": tier,
                        "channel": channel,
                        "creator_name": creator_name,
                        "creator_upi_id": collab.user.upi_id if collab.user else None,
                        "brand_name": collab.brand_name,
                        "agency_name": collab.agency_name,
                        "contact_person": collab.contact_person,
                        "amount": decimal_to_number(collab.amount),
                        "paid_amount": decimal_to_number(paid_total),
                        "balance": decimal_to_number(balance),
                        "currency": collab.currency,
                        "due_date": collab.due_date.isoformat(),
                        "overdue_days": overdue_days,
                    }
                    draft = await followup_agent.generate_draft(context)
                    followup = FollowUp(
                        collaboration_id=collab.id,
                        channel=channel,
                        tier=tier,
                        subject=draft.subject,
                        generated_message=draft.message,
                        status="DRAFT",
                    )
                    try:
                        await followup_repo.create(followup)
                        summary.drafts_created += 1
                    except IntegrityError:
                        await session.rollback()

                await session.commit()
            except Exception as exc:
                await session.rollback()
                summary.errors += 1
                logger.error("Error processing collaboration %s: %s", collab.id, type(exc).__name__)
    finally:
        if owns_session:
            await session.close()
        summary.duration_seconds = round(time.perf_counter() - started, 3)
        logger.info(
            "Daily scan complete scanned=%d updated=%d drafts_created=%d errors=%d duration=%.3fs",
            summary.scanned,
            summary.updated,
            summary.drafts_created,
            summary.errors,
            summary.duration_seconds,
        )

    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description="Run CreatorPay AI daily scan job.")
    parser.add_argument("--force", action="store_true", help="Bypass daily Redis lock for local development.")
    args = parser.parse_args()

    settings = get_settings()
    setup_logging(settings.LOG_LEVEL)
    asyncio.run(run_daily_scan(force=args.force))


if __name__ == "__main__":
    main()
