import math
from datetime import datetime, timezone
from typing import Any
from uuid import UUID

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.followup_agent import FollowUpAgent
from app.core.errors import AppError
from app.core.redis_client import cache_client
from app.integrations.email_client import EmailClient, EmailSendError
from app.integrations.whatsapp_client import WhatsAppClient, WhatsAppSendError, build_wa_me_url
from app.models.followup import FollowUp
from app.models.user import User
from app.repositories.collaboration_repo import CollaborationRepository
from app.repositories.followup_repo import FollowUpRepository
from app.schemas.common import PaginationMeta
from app.schemas.followup import FollowUpGenerateRequest, FollowUpUpdateRequest
from app.services.status_rules import (
    calculate_balance,
    calculate_overdue_days,
    calculate_paid_total,
    calculate_status,
    decimal_to_number,
    select_tier_for_dates,
)

ALLOWED_CHANNELS = {"EMAIL", "WHATSAPP"}
ALLOWED_TIERS = {"DUE_SOON", "SOFT", "FIRM", "ESCALATION", "FINAL"}
ALLOWED_FOLLOWUP_STATUSES = {"DRAFT", "SENT", "DISCARDED", "FAILED"}


def _iso_utc(dt: datetime | None) -> str | None:
    if dt is None:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


class FollowUpService:
    def __init__(
        self,
        db: AsyncSession,
        agent: FollowUpAgent | None = None,
        email_client: EmailClient | None = None,
        whatsapp_client: WhatsAppClient | None = None,
    ) -> None:
        self.db = db
        self.collab_repo = CollaborationRepository(db)
        self.followup_repo = FollowUpRepository(db)
        self.agent = agent or FollowUpAgent()
        self.email_client = email_client or EmailClient()
        self.whatsapp_client = whatsapp_client or WhatsAppClient()

    @staticmethod
    def serialize(followup: FollowUp, *, fallback_used: bool | None = None) -> dict[str, Any]:
        collab = followup.collaboration
        body_text = followup.edited_message or followup.generated_message
        wa_me_url = (
            build_wa_me_url(collab.contact_phone, body_text)
            if followup.channel == "WHATSAPP" and collab and collab.contact_phone
            else None
        )
        payload: dict[str, Any] = {
            "id": str(followup.id),
            "collaboration_id": str(followup.collaboration_id),
            "brand_name": collab.brand_name if collab else None,
            "contact_person": collab.contact_person if collab else None,
            "contact_email": collab.contact_email if collab else None,
            "contact_phone": collab.contact_phone if collab else None,
            "wa_me_url": wa_me_url,
            "channel": followup.channel,
            "tier": followup.tier,
            "subject": followup.subject,
            "generated_message": followup.generated_message,
            "edited_message": followup.edited_message,
            "status": followup.status,
            "provider_message_id": followup.provider_message_id,
            "error_message": followup.error_message,
            "sent_at": _iso_utc(followup.sent_at),
            "created_at": _iso_utc(followup.created_at),
            "updated_at": _iso_utc(followup.updated_at),
        }
        if fallback_used is not None:
            payload["fallback_used"] = fallback_used
        return payload

    async def _get_owned_followup(self, user_id: UUID, followup_id: UUID) -> FollowUp:
        followup = await self.followup_repo.get_by_id(followup_id)
        if followup is None or followup.collaboration is None or followup.collaboration.deleted_at is not None:
            raise AppError("FOLLOWUP_NOT_FOUND", "Follow-up not found.", status_code=404)
        if followup.collaboration.user_id != user_id:
            raise AppError("FORBIDDEN", "You do not have access to this follow-up.", status_code=403)
        return followup

    async def generate(self, user: User, payload: FollowUpGenerateRequest) -> dict[str, Any]:
        collab = await self.collab_repo.get_by_id(payload.collaboration_id, include_relations=True)
        if collab is None:
            raise AppError("COLLAB_NOT_FOUND", "Collaboration not found.", status_code=404)
        if collab.user_id != user.id:
            raise AppError("FORBIDDEN", "You do not have access to this collaboration.", status_code=403)

        paid_total = calculate_paid_total(collab.payments)
        balance = calculate_balance(collab.amount, paid_total)
        status = calculate_status(
            is_cancelled=(collab.status == "CANCELLED"),
            amount=collab.amount,
            paid_total=paid_total,
            due_date=collab.due_date,
        )

        if status == "PAID":
            raise AppError("COLLAB_ALREADY_PAID", "Cannot generate follow-up for a paid collaboration.", status_code=409)
        if status == "CANCELLED":
            raise AppError("COLLAB_CANCELLED", "Cannot generate follow-up for a cancelled collaboration.", status_code=409)

        if payload.channel == "EMAIL" and not collab.contact_email:
            raise AppError(
                "MISSING_CONTACT_EMAIL",
                "Collaboration does not have a contact email address.",
                status_code=422,
            )
        if payload.channel == "WHATSAPP" and not collab.contact_phone:
            raise AppError(
                "MISSING_CONTACT_PHONE",
                "Collaboration does not have a contact phone number.",
                status_code=422,
            )

        tier = payload.tier or select_tier_for_dates(collab.due_date) or "DUE_SOON"

        existing = await self.followup_repo.get_live_for_key(collab.id, tier, payload.channel)
        if existing is not None:
            raise AppError(
                "DUPLICATE_FOLLOWUP",
                f"A live {payload.channel} follow-up already exists for tier {tier}.",
                status_code=409,
            )

        overdue_days = calculate_overdue_days(status, collab.due_date)
        context = {
            "tier": tier,
            "channel": payload.channel,
            "creator_name": user.name,
            "creator_upi_id": user.upi_id,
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

        try:
            draft = await self.agent.generate_draft(context)
        except Exception as exc:
            raise AppError(
                "AI_GENERATION_FAILED",
                "Could not generate follow-up draft. Please retry.",
                status_code=502,
            ) from exc

        followup = FollowUp(
            collaboration_id=collab.id,
            channel=payload.channel,
            tier=tier,
            subject=draft.subject,
            generated_message=draft.message,
            status="DRAFT",
        )
        try:
            await self.followup_repo.create(followup)
            await self.db.commit()
        except IntegrityError as exc:
            await self.db.rollback()
            raise AppError(
                "DUPLICATE_FOLLOWUP",
                f"A live {payload.channel} follow-up already exists for tier {tier}.",
                status_code=409,
            ) from exc

        created = await self.followup_repo.get_by_id(followup.id)
        assert created is not None
        return self.serialize(created, fallback_used=draft.fallback_used)

    async def list_followups(
        self,
        user_id: UUID,
        *,
        status: str | None = None,
        channel: str | None = None,
        tier: str | None = None,
        collaboration_id: UUID | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[dict[str, Any]], PaginationMeta]:
        if page < 1 or not (1 <= page_size <= 100):
            raise AppError("INVALID_INPUT", "Invalid pagination parameters.", status_code=400)
        if status and status not in ALLOWED_FOLLOWUP_STATUSES:
            raise AppError("INVALID_INPUT", f"Invalid status '{status}'.", status_code=400)
        if channel and channel not in ALLOWED_CHANNELS:
            raise AppError("INVALID_INPUT", f"Invalid channel '{channel}'.", status_code=400)
        if tier and tier not in ALLOWED_TIERS:
            raise AppError("INVALID_INPUT", f"Invalid tier '{tier}'.", status_code=400)

        items, total = await self.followup_repo.list_for_user(
            user_id=user_id,
            status=status,
            channel=channel,
            tier=tier,
            collaboration_id=collaboration_id,
            page=page,
            page_size=page_size,
        )
        meta = PaginationMeta(
            page=page,
            page_size=page_size,
            total_items=total,
            total_pages=math.ceil(total / page_size) if total > 0 else 0,
        )
        return [self.serialize(f) for f in items], meta

    async def get_one(self, user_id: UUID, followup_id: UUID) -> dict[str, Any]:
        followup = await self._get_owned_followup(user_id, followup_id)
        return self.serialize(followup)

    async def edit(self, user_id: UUID, followup_id: UUID, payload: FollowUpUpdateRequest) -> dict[str, Any]:
        followup = await self._get_owned_followup(user_id, followup_id)
        if followup.status == "SENT":
            raise AppError("FOLLOWUP_ALREADY_SENT", "Follow-up has already been sent.", status_code=409)
        if followup.status == "DISCARDED":
            raise AppError("INVALID_STATUS_TRANSITION", "Cannot edit a discarded follow-up.", status_code=422)

        updates = payload.model_dump(exclude_unset=True)
        if "subject" in updates and followup.channel == "EMAIL":
            followup.subject = updates["subject"]
        if "edited_message" in updates:
            followup.edited_message = updates["edited_message"]
        followup.updated_at = datetime.now(timezone.utc)

        await self.db.commit()
        return self.serialize(followup)

    async def regenerate(self, user: User, followup_id: UUID) -> dict[str, Any]:
        followup = await self._get_owned_followup(user.id, followup_id)
        if followup.status == "SENT":
            raise AppError("FOLLOWUP_ALREADY_SENT", "Follow-up has already been sent.", status_code=409)
        if followup.status == "DISCARDED":
            raise AppError("INVALID_STATUS_TRANSITION", "Cannot regenerate a discarded follow-up.", status_code=422)

        collab = await self.collab_repo.get_by_id(followup.collaboration_id, include_relations=True)
        if collab is None:
            raise AppError("COLLAB_NOT_FOUND", "Collaboration not found.", status_code=404)

        paid_total = calculate_paid_total(collab.payments)
        balance = calculate_balance(collab.amount, paid_total)
        status = calculate_status(
            is_cancelled=(collab.status == "CANCELLED"),
            amount=collab.amount,
            paid_total=paid_total,
            due_date=collab.due_date,
        )
        if status == "PAID":
            raise AppError("COLLAB_ALREADY_PAID", "Cannot regenerate follow-up for a paid collaboration.", status_code=409)
        if status == "CANCELLED":
            raise AppError("COLLAB_CANCELLED", "Cannot regenerate follow-up for a cancelled collaboration.", status_code=409)

        overdue_days = calculate_overdue_days(status, collab.due_date)
        context = {
            "tier": followup.tier,
            "channel": followup.channel,
            "creator_name": user.name,
            "creator_upi_id": user.upi_id,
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

        try:
            draft = await self.agent.generate_draft(context)
        except Exception as exc:
            raise AppError(
                "AI_GENERATION_FAILED",
                "Could not regenerate follow-up draft. Please retry.",
                status_code=502,
            ) from exc

        followup.subject = draft.subject
        followup.generated_message = draft.message
        followup.edited_message = None
        followup.status = "DRAFT"
        followup.error_message = None
        followup.updated_at = datetime.now(timezone.utc)
        await self.db.commit()

        refreshed = await self.followup_repo.get_by_id(followup.id)
        assert refreshed is not None
        return self.serialize(refreshed, fallback_used=draft.fallback_used)

    async def send_email(
        self,
        user: User,
        followup_id: UUID,
        idempotency_key: str | None = None,
    ) -> dict[str, Any]:
        cache_key = f"idempotency:send_email:{user.id}:{followup_id}:{idempotency_key}" if idempotency_key else None
        if cache_key:
            cached = await cache_client.get_json(cache_key)
            if cached is not None:
                return cached

        followup = await self._get_owned_followup(user.id, followup_id)
        if followup.status == "SENT":
            raise AppError("FOLLOWUP_ALREADY_SENT", "Follow-up has already been sent.", status_code=409)
        if followup.status == "DISCARDED":
            raise AppError("INVALID_STATUS_TRANSITION", "Cannot send a discarded follow-up.", status_code=422)
        if followup.channel != "EMAIL":
            raise AppError(
                "FOLLOWUP_CHANNEL_MISMATCH",
                "This follow-up is for WHATSAPP, not EMAIL.",
                status_code=422,
            )

        collab = followup.collaboration
        if not collab.contact_email:
            raise AppError(
                "MISSING_CONTACT_EMAIL",
                "Collaboration does not have a contact email address.",
                status_code=422,
            )

        body_text = followup.edited_message or followup.generated_message
        subject = followup.subject or f"Payment reminder: {collab.brand_name} collaboration"

        try:
            delivery = await self.email_client.send_email_for_creator(
                creator=user,
                to_email=collab.contact_email,
                subject=subject,
                body_text=body_text,
            )
            provider_id = delivery.provider_message_id
        except EmailSendError as exc:
            followup.status = "FAILED"
            followup.error_message = str(exc)
            followup.updated_at = datetime.now(timezone.utc)
            await self.db.commit()
            raise AppError(
                "EMAIL_SEND_FAILED",
                str(exc) if "connected Gmail" in str(exc) else "Email could not be sent. Please retry.",
                status_code=502,
            ) from exc

        now = datetime.now(timezone.utc)
        followup.status = "SENT"
        followup.provider_message_id = provider_id
        followup.error_message = None
        followup.sent_at = now
        followup.updated_at = now
        await self.db.commit()

        result = {
            "id": str(followup.id),
            "status": "SENT",
            "channel": "EMAIL",
            "sender_mode": delivery.sender_mode,
            "sent_from": delivery.sent_from,
            "provider_message_id": provider_id,
            "sent_at": _iso_utc(now),
        }
        if cache_key:
            await cache_client.set_json(cache_key, result, ex=86400)
        return result

    async def send_whatsapp(
        self,
        user_id: UUID,
        followup_id: UUID,
        idempotency_key: str | None = None,
    ) -> dict[str, Any]:
        cache_key = f"idempotency:send_whatsapp:{user_id}:{followup_id}:{idempotency_key}" if idempotency_key else None
        if cache_key:
            cached = await cache_client.get_json(cache_key)
            if cached is not None:
                return cached

        followup = await self._get_owned_followup(user_id, followup_id)
        if followup.status == "SENT":
            raise AppError("FOLLOWUP_ALREADY_SENT", "Follow-up has already been sent.", status_code=409)
        if followup.status == "DISCARDED":
            raise AppError("INVALID_STATUS_TRANSITION", "Cannot send a discarded follow-up.", status_code=422)
        if followup.channel != "WHATSAPP":
            raise AppError(
                "FOLLOWUP_CHANNEL_MISMATCH",
                "This follow-up is for EMAIL, not WHATSAPP.",
                status_code=422,
            )

        collab = followup.collaboration
        if not collab.contact_phone:
            raise AppError(
                "MISSING_CONTACT_PHONE",
                "Collaboration does not have a contact phone number.",
                status_code=422,
            )

        body_text = followup.edited_message or followup.generated_message

        try:
            delivery = await self.whatsapp_client.send_whatsapp_detailed(
                to_phone=collab.contact_phone,
                body_text=body_text,
            )
            provider_id = delivery.provider_message_id
            delivery_mode = delivery.delivery_mode
        except WhatsAppSendError as exc:
            followup.status = "FAILED"
            followup.error_message = str(exc)
            followup.updated_at = datetime.now(timezone.utc)
            await self.db.commit()
            raise AppError(
                "WHATSAPP_SEND_FAILED",
                "WhatsApp message could not be sent. Please retry.",
                status_code=502,
            ) from exc

        now = datetime.now(timezone.utc)
        followup.status = "SENT"
        followup.provider_message_id = provider_id
        followup.error_message = None
        followup.sent_at = now
        followup.updated_at = now
        await self.db.commit()

        result = {
            "id": str(followup.id),
            "status": "SENT",
            "channel": "WHATSAPP",
            "delivery_mode": delivery_mode,
            "provider_message_id": provider_id,
            "wa_me_url": build_wa_me_url(collab.contact_phone, body_text),
            "sent_at": _iso_utc(now),
        }
        if cache_key:
            await cache_client.set_json(cache_key, result, ex=86400)
        return result

    async def discard(self, user_id: UUID, followup_id: UUID) -> dict[str, Any]:
        followup = await self._get_owned_followup(user_id, followup_id)
        if followup.status == "SENT":
            raise AppError("FOLLOWUP_ALREADY_SENT", "Follow-up has already been sent.", status_code=409)

        followup.status = "DISCARDED"
        followup.updated_at = datetime.now(timezone.utc)
        await self.db.commit()
        return {
            "id": str(followup.id),
            "status": "DISCARDED",
        }
