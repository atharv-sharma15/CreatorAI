import re

from fastapi import APIRouter, Depends, status
from pydantic import BaseModel, Field, field_validator

from app.api.v1.deps import require_admin
from app.core.errors import AppError
from app.core.rate_limit import enforce_rate_limit
from app.integrations.ai_client import AIClient
from app.integrations.whatsapp_client import WhatsAppClient, WhatsAppSendError, build_wa_me_url
from app.models.user import User
from app.schemas.common import success_response

router = APIRouter(prefix="/integrations", tags=["Integrations (Admin)"])

PHONE_RE = re.compile(r"^\+?\d{8,20}$")


class WhatsAppTestRequest(BaseModel):
    to_phone: str = Field(..., min_length=8, max_length=20)
    message: str = Field(..., min_length=1, max_length=1500)

    @field_validator("to_phone")
    @classmethod
    def validate_phone(cls, v: str) -> str:
        cleaned = v.strip().replace(" ", "").replace("-", "")
        if not PHONE_RE.match(cleaned):
            raise ValueError("Enter a valid phone number (8-20 digits with country code, e.g. +919876543210).")
        return cleaned

    @field_validator("message")
    @classmethod
    def clean_message(cls, v: str) -> str:
        cleaned = v.strip()
        if not cleaned:
            raise ValueError("Message cannot be empty.")
        return cleaned


@router.get("/ai/status", status_code=status.HTTP_200_OK)
async def ai_status(_admin: User = Depends(require_admin)) -> dict:
    return success_response("AI provider status fetched.", AIClient.get_status())


@router.get("/whatsapp/status", status_code=status.HTTP_200_OK)
async def whatsapp_status(_admin: User = Depends(require_admin)) -> dict:
    return success_response("WhatsApp integration status fetched.", WhatsAppClient.get_status())


@router.post("/whatsapp/test", status_code=status.HTTP_200_OK)
async def whatsapp_test_send(
    payload: WhatsAppTestRequest,
    admin_user: User = Depends(require_admin),
) -> dict:
    await enforce_rate_limit("whatsapp_test", str(admin_user.id), limit=10, window_seconds=3600)
    client = WhatsAppClient()
    try:
        result = await client.send_whatsapp_detailed(
            to_phone=payload.to_phone,
            body_text=payload.message,
        )
    except WhatsAppSendError as exc:
        raise AppError("WHATSAPP_SEND_FAILED", str(exc), status_code=502) from exc

    return success_response(
        "Test WhatsApp message processed.",
        {
            "provider_message_id": result.provider_message_id,
            "delivery_mode": result.delivery_mode,
            "to_phone": result.to_phone,
            "wa_me_url": build_wa_me_url(result.to_phone, payload.message),
        },
    )
