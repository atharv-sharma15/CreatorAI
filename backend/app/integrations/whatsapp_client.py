from dataclasses import dataclass
import logging
import re
import uuid
from urllib.parse import quote

import httpx

from app.core.config import get_settings

logger = logging.getLogger(__name__)


class WhatsAppSendError(Exception):
    pass


@dataclass
class WhatsAppDeliveryResult:
    provider_message_id: str
    delivery_mode: str  # "META" | "TWILIO" | "MOCK"
    to_phone: str


def normalize_e164_phone(raw_phone: str) -> str:
    cleaned = re.sub(r"[\s\-()]", "", raw_phone.strip())
    if cleaned.startswith("whatsapp:"):
        cleaned = cleaned[len("whatsapp:") :]
    if not cleaned.startswith("+"):
        if len(cleaned) == 10 and cleaned.isdigit():
            cleaned = f"+91{cleaned}"
        else:
            cleaned = f"+{cleaned}"
    return cleaned


def build_wa_me_url(phone: str, text: str) -> str:
    digits = re.sub(r"\D", "", normalize_e164_phone(phone))
    return f"https://wa.me/{digits}?text={quote(text)}"


class WhatsAppClient:
    """Dual-provider WhatsApp delivery client supporting Meta Cloud API and Twilio."""

    @staticmethod
    def get_status() -> dict[str, object]:
        settings = get_settings()
        pref = settings.WHATSAPP_PROVIDER.strip().lower()
        has_meta = bool(settings.META_WHATSAPP_TOKEN and settings.META_WHATSAPP_PHONE_NUMBER_ID)
        has_twilio = bool(settings.TWILIO_ACCOUNT_SID and settings.TWILIO_AUTH_TOKEN)

        active_provider = "unconfigured"
        live_enabled = False
        sender = None

        if pref == "meta" or (pref == "auto" and has_meta):
            if has_meta:
                active_provider = "meta"
                live_enabled = True
                sender = settings.META_WHATSAPP_PHONE_NUMBER_ID
        elif pref == "twilio" or (pref == "auto" and has_twilio):
            if has_twilio:
                active_provider = "twilio"
                live_enabled = True
                sender = settings.TWILIO_WHATSAPP_FROM

        if not live_enabled and (pref == "mock" or settings.DEV_MOCK_PROVIDERS):
            active_provider = "mock"

        return {
            "active_provider": active_provider,
            "live_enabled": live_enabled,
            "meta_configured": has_meta,
            "twilio_configured": has_twilio,
            "sender": sender,
            "dev_mock_enabled": settings.DEV_MOCK_PROVIDERS,
        }

    async def send_whatsapp(self, to_phone: str, body_text: str) -> str:
        result = await self.send_whatsapp_detailed(to_phone=to_phone, body_text=body_text)
        return result.provider_message_id

    async def send_whatsapp_detailed(self, to_phone: str, body_text: str) -> WhatsAppDeliveryResult:
        settings = get_settings()
        normalized = normalize_e164_phone(to_phone)
        pref = settings.WHATSAPP_PROVIDER.strip().lower()

        has_meta = bool(settings.META_WHATSAPP_TOKEN and settings.META_WHATSAPP_PHONE_NUMBER_ID)
        has_twilio = bool(settings.TWILIO_ACCOUNT_SID and settings.TWILIO_AUTH_TOKEN)

        if pref == "meta" or (pref == "auto" and has_meta):
            if not has_meta:
                raise WhatsAppSendError("Meta WhatsApp Cloud API credentials are not configured")
            msg_id = await self._send_via_meta(normalized, body_text)
            return WhatsAppDeliveryResult(provider_message_id=msg_id, delivery_mode="META", to_phone=normalized)

        if pref == "twilio" or (pref == "auto" and has_twilio):
            if not has_twilio:
                raise WhatsAppSendError("Twilio WhatsApp credentials are not configured")
            msg_id = await self._send_via_twilio(normalized, body_text)
            return WhatsAppDeliveryResult(provider_message_id=msg_id, delivery_mode="TWILIO", to_phone=normalized)

        if pref == "mock" or settings.DEV_MOCK_PROVIDERS:
            mock_id = f"SMdev{uuid.uuid4().hex[:12]}"
            logger.info("Simulated WhatsApp delivery provider_message_id=%s", mock_id)
            return WhatsAppDeliveryResult(provider_message_id=mock_id, delivery_mode="MOCK", to_phone=normalized)

        raise WhatsAppSendError("No WhatsApp provider (Meta Cloud API or Twilio) is configured")

    async def _send_via_meta(self, to_e164: str, body_text: str) -> str:
        settings = get_settings()
        digits = re.sub(r"\D", "", to_e164)
        url = (
            f"https://graph.facebook.com/{settings.META_WHATSAPP_API_VERSION}/"
            f"{settings.META_WHATSAPP_PHONE_NUMBER_ID}/messages"
        )
        headers = {
            "Authorization": f"Bearer {settings.META_WHATSAPP_TOKEN}",
            "Content-Type": "application/json",
        }
        payload = {
            "messaging_product": "whatsapp",
            "recipient_type": "individual",
            "to": digits,
            "type": "text",
            "text": {"preview_url": False, "body": body_text},
        }
        try:
            async with httpx.AsyncClient(timeout=15) as client:
                resp = await client.post(url, headers=headers, json=payload)
                resp.raise_for_status()
                data = resp.json()
                messages = data.get("messages") or []
                if not messages or not messages[0].get("id"):
                    raise WhatsAppSendError("Meta Cloud API returned no message id")
                return str(messages[0]["id"])
        except httpx.HTTPStatusError as exc:
            logger.error("Meta WhatsApp delivery failed status=%s", exc.response.status_code)
            raise WhatsAppSendError(f"Meta WhatsApp API error ({exc.response.status_code})") from exc
        except Exception as exc:
            logger.error("Meta WhatsApp delivery failed: %s", type(exc).__name__)
            raise WhatsAppSendError("Meta WhatsApp delivery failed") from exc

    async def _send_via_twilio(self, to_e164: str, body_text: str) -> str:
        settings = get_settings()
        url = f"https://api.twilio.com/2010-04-01/Accounts/{settings.TWILIO_ACCOUNT_SID}/Messages.json"
        data = {
            "From": settings.TWILIO_WHATSAPP_FROM,
            "To": f"whatsapp:{to_e164}",
            "Body": body_text,
        }
        try:
            async with httpx.AsyncClient(timeout=15) as client:
                resp = await client.post(
                    url,
                    data=data,
                    auth=(settings.TWILIO_ACCOUNT_SID, settings.TWILIO_AUTH_TOKEN),
                )
                resp.raise_for_status()
                payload = resp.json()
                sid = payload.get("sid")
                if not sid:
                    raise WhatsAppSendError("Twilio returned no message SID")
                return str(sid)
        except httpx.HTTPStatusError as exc:
            logger.error("Twilio WhatsApp delivery failed status=%s", exc.response.status_code)
            raise WhatsAppSendError(f"Twilio WhatsApp error ({exc.response.status_code})") from exc
        except Exception as exc:
            logger.error("Twilio WhatsApp delivery failed: %s", type(exc).__name__)
            raise WhatsAppSendError("Twilio WhatsApp delivery failed") from exc
