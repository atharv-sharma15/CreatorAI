import asyncio
import logging
import smtplib
import uuid
from email.message import EmailMessage

import httpx

from app.core.config import get_settings

logger = logging.getLogger(__name__)


class EmailSendError(Exception):
    pass


class EmailClient:
    """Resend & optional SMTP email delivery client."""

    @staticmethod
    def is_live_configured() -> bool:
        settings = get_settings()
        return bool(
            settings.RESEND_API_KEY
            or (settings.SMTP_HOST and settings.SMTP_USER and settings.SMTP_PASSWORD)
        )

    async def send_email(self, to_email: str, subject: str, body_text: str) -> str:
        settings = get_settings()

        if settings.RESEND_API_KEY:
            return await self._send_via_resend(to_email, subject, body_text)

        if settings.SMTP_HOST and settings.SMTP_USER and settings.SMTP_PASSWORD:
            return await self._send_via_smtp(to_email, subject, body_text)

        if settings.DEV_MOCK_PROVIDERS:
            mock_id = f"re_dev_{uuid.uuid4().hex[:10]}"
            logger.info("Simulated email delivery provider_message_id=%s", mock_id)
            return mock_id

        raise EmailSendError("No email provider (Resend or SMTP) is configured")

    async def _send_via_resend(self, to_email: str, subject: str, body_text: str) -> str:
        settings = get_settings()
        headers = {
            "Authorization": f"Bearer {settings.RESEND_API_KEY}",
            "Content-Type": "application/json",
        }
        payload = {
            "from": settings.RESEND_FROM_EMAIL,
            "to": [to_email],
            "subject": subject,
            "text": body_text,
        }
        try:
            async with httpx.AsyncClient(timeout=15) as client:
                resp = await client.post("https://api.resend.com/emails", headers=headers, json=payload)
                resp.raise_for_status()
                data = resp.json()
                message_id = data.get("id")
                if not message_id:
                    raise EmailSendError("Resend returned no message id")
                return str(message_id)
        except httpx.HTTPStatusError as exc:
            logger.error(
                "Resend email delivery failed status=%s detail=%s",
                exc.response.status_code,
                exc.response.text[:300],
            )
            raise EmailSendError("Email delivery failed") from exc
        except Exception as exc:
            logger.error("Resend email delivery failed: %s", type(exc).__name__)
            raise EmailSendError("Email delivery failed") from exc

    async def _send_via_smtp(self, to_email: str, subject: str, body_text: str) -> str:
        settings = get_settings()
        msg_id = f"smtp_{uuid.uuid4().hex[:12]}"

        def _send_sync() -> None:
            msg = EmailMessage()
            msg["Subject"] = subject
            msg["From"] = settings.SMTP_FROM_EMAIL or settings.SMTP_USER
            msg["To"] = to_email
            msg.set_content(body_text)

            with smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT, timeout=15) as server:
                server.starttls()
                server.login(settings.SMTP_USER, settings.SMTP_PASSWORD)
                server.send_message(msg)

        try:
            await asyncio.to_thread(_send_sync)
            return msg_id
        except Exception as exc:
            logger.error("SMTP email delivery failed: %s", type(exc).__name__)
            raise EmailSendError("SMTP email delivery failed") from exc
