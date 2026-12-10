from uuid import UUID

from fastapi import APIRouter, Depends, Header, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.deps import get_current_user
from app.core.rate_limit import enforce_rate_limit
from app.db.session import get_db
from app.jobs.daily_scan import run_daily_scan
from app.models.user import User
from app.schemas.common import success_response
from app.schemas.followup import FollowUpGenerateRequest, FollowUpUpdateRequest
from app.services.followup_service import FollowUpService

router = APIRouter(prefix="/followups", tags=["Follow-Ups"])


@router.post("/generate", status_code=status.HTTP_201_CREATED)
async def generate_followup(
    payload: FollowUpGenerateRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    await enforce_rate_limit("ai_generate", str(current_user.id), limit=30, window_seconds=3600)
    data = await FollowUpService(db).generate(current_user, payload)
    return success_response("Follow-up draft generated successfully.", data)


@router.post("/scan", status_code=status.HTTP_200_OK)
async def scan_my_collaborations(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    await enforce_rate_limit("ai_generate", str(current_user.id), limit=30, window_seconds=3600)
    summary = await run_daily_scan(db, force=True, user_id=current_user.id)
    return success_response(
        "AI scan completed.",
        {
            "scanned": summary.scanned,
            "updated": summary.updated,
            "drafts_created": summary.drafts_created,
            "errors": summary.errors,
            "duration_seconds": summary.duration_seconds,
        },
    )


@router.get("", status_code=status.HTTP_200_OK)
async def list_followups(
    status_filter: str | None = Query(default=None, alias="status"),
    channel: str | None = Query(default=None),
    tier: str | None = Query(default=None),
    collaboration_id: UUID | None = Query(default=None),
    page: int = Query(default=1),
    page_size: int = Query(default=20),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    data, meta = await FollowUpService(db).list_followups(
        current_user.id,
        status=status_filter,
        channel=channel,
        tier=tier,
        collaboration_id=collaboration_id,
        page=page,
        page_size=page_size,
    )
    return success_response("Follow-ups fetched successfully.", data, meta=meta)


@router.get("/{followup_id}", status_code=status.HTTP_200_OK)
async def get_followup(
    followup_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    data = await FollowUpService(db).get_one(current_user.id, followup_id)
    return success_response("Follow-up fetched successfully.", data)


@router.put("/{followup_id}", status_code=status.HTTP_200_OK)
async def edit_followup(
    followup_id: UUID,
    payload: FollowUpUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    data = await FollowUpService(db).edit(current_user.id, followup_id, payload)
    return success_response("Follow-up updated successfully.", data)


@router.post("/{followup_id}/regenerate", status_code=status.HTTP_200_OK)
async def regenerate_followup(
    followup_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    await enforce_rate_limit("ai_generate", str(current_user.id), limit=30, window_seconds=3600)
    data = await FollowUpService(db).regenerate(current_user, followup_id)
    return success_response("Follow-up draft regenerated successfully.", data)


@router.post("/{followup_id}/send-email", status_code=status.HTTP_200_OK)
async def send_email(
    followup_id: UUID,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    await enforce_rate_limit("send_followup", str(current_user.id), limit=60, window_seconds=3600)
    data = await FollowUpService(db).send_email(current_user.id, followup_id, idempotency_key=idempotency_key)
    return success_response("Email sent successfully.", data)


@router.post("/{followup_id}/send-whatsapp", status_code=status.HTTP_200_OK)
async def send_whatsapp(
    followup_id: UUID,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    await enforce_rate_limit("send_followup", str(current_user.id), limit=60, window_seconds=3600)
    data = await FollowUpService(db).send_whatsapp(current_user.id, followup_id, idempotency_key=idempotency_key)
    return success_response("WhatsApp message sent successfully.", data)


@router.post("/{followup_id}/discard", status_code=status.HTTP_200_OK)
async def discard_followup(
    followup_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    data = await FollowUpService(db).discard(current_user.id, followup_id)
    return success_response("Follow-up discarded.", data)
