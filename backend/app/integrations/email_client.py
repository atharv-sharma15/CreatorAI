import asyncio
from dataclasses import dataclass
import logging
import smtplib
import uuid
from email.message import EmailMessage
from email.utils import formataddr, parseaddr

import httpx

from app.core.config import get_settings
from app.core.security import decrypt_secret
from app.integrations.gmail_client import GmailClient, GmailSendError
from app.models.user import User

logger = logging.getLogger(__name__)


class EmailSendError(Exception):
    pass


@dataclass
class EmailDeliveryResult:
    provider_message_id: str
    sender_mode: str  # "GMAIL_OAUTH" | "PERSONAL_SMTP" | "PLATFORM_REPLY_TO" | "MOCK"
    sent_from: str


class EmailClient:
    """Resend, SMTP, and per-creator Gmail OAuth / personal SMTP email client."""

    def __init__(self, gmail_client: GmailClient | None = None) -> None:
        self.gmail_client = gmail_client or GmailClient()

    @staticmethod
    def is_live_configured() -> bool:
        settings = get_settings()
        return bool(
            settings.RESEND_API_KEY
            or (settings.SMTP_HOST and settings.SMTP_USER and settings.SMTP_PASSWORD)
        )

    @staticmethod
    async def verify_smtp_credentials(host: str, port: int, username: str, password: str) -> None:
        def _check_sync() -> None:
            with smtplib.SMTP(host, port, timeout=15) as server:
                server.starttls()
                server.login(username, password)

        try:
            await asyncio.to_thread(_check_sync)
        except Exception as exc:
            logger.warning("Personal SMTP verification failed: %s", type(exc).__name__)
            raise EmailSendError(
                "Could not sign in to your SMTP server. Double-check your email, host, port, and App Password."
            ) from exc

    async def send_email(
        self,
        to_email: str,
        subject: str,
        body_text: str,
        *,
        from_name: str | None = None,
        reply_to: str | None = None,
    ) -> str:
        """System / platform email delivery (used for OTPs and fallback follow-ups)."""
        settings = get_settings()

        if settings.RESEND_API_KEY:
            return await self._send_via_resend(
                to_email=to_email,
                subject=subject,
                body_text=body_text,
                from_name=from_name,
                reply_to=reply_to,
            )

        if settings.SMTP_HOST and settings.SMTP_USER and settings.SMTP_PASSWORD:
            return await self._send_via_smtp(
                host=settings.SMTP_HOST,
                port=settings.SMTP_PORT,
                username=settings.SMTP_USER,
                password=settings.SMTP_PASSWORD,
                from_header=self._build_from_header(settings.SMTP_FROM_EMAIL or settings.SMTP_USER, from_name),
                to_email=to_email,
                subject=subject,
                body_text=body_text,
                reply_to=reply_to,
            )

        if settings.DEV_MOCK_PROVIDERS:
            mock_id = f"re_dev_{uuid.uuid4().hex[:10]}"
            logger.info("Simulated email delivery provider_message_id=%s", mock_id)
            return mock_id

        raise EmailSendError("No email provider (Resend or SMTP) is configured")

    async def send_email_for_creator(
        self,
        *,
        creator: User,
        to_email: str,
        subject: str,
        body_text: str,
    ) -> EmailDeliveryResult:
        """
        Sends a follow-up email on behalf of a creator:
        1. Creator's connected Gmail OAuth (literally FROM creator's Gmail)
        2. Creator's connected Personal SMTP (literally FROM creator's email)
        3. Platform sender with From="{creator.name} via CreatorPay" + Reply-To=creator.email
        """
        # 1. Creator's connected Gmail OAuth
        if creator.gmail_refresh_token_enc and creator.gmail_connected_email:
            try:
                refresh_token = decrypt_secret(creator.gmail_refresh_token_enc)
                msg_id = await self.gmail_client.send_via_gmail_api(
                    refresh_token=refresh_token,
                    from_name=creator.name,
                    from_email=creator.gmail_connected_email,
                    to_email=to_email,
                    subject=subject,
                    body_text=body_text,
                )
                return EmailDeliveryResult(
                    provider_message_id=msg_id,
                    sender_mode="GMAIL_OAUTH",
                    sent_from=creator.gmail_connected_email,
                )
            except GmailSendError as exc:
                raise EmailSendError(
                    "Could not send via your connected Gmail account. Try reconnecting Gmail in Account."
                ) from exc

        # 2. Creator's connected Personal SMTP
        if (
            creator.custom_smtp_host
            and creator.custom_smtp_port
            and creator.custom_smtp_user
            and creator.custom_smtp_password_enc
        ):
            password = decrypt_secret(creator.custom_smtp_password_enc)
            msg_id = await self._send_via_smtp(
                host=creator.custom_smtp_host,
                port=creator.custom_smtp_port,
                username=creator.custom_smtp_user,
                password=password,
                from_header=formataddr((creator.name, creator.custom_smtp_user)),
                to_email=to_email,
                subject=subject,
                body_text=body_text,
                reply_to=formataddr((creator.name, creator.email)),
            )
            return EmailDeliveryResult(
                provider_message_id=msg_id,
                sender_mode="PERSONAL_SMTP",
                sent_from=creator.custom_smtp_user,
            )

        # 3. Platform fallback with creator display name + Reply-To
        reply_to = formataddr((creator.name, creator.email))
        from_display = f"{creator.name} via CreatorPay"
        msg_id = await self.send_email(
            to_email=to_email,
            subject=subject,
            body_text=body_text,
            from_name=from_display,
            reply_to=reply_to,
        )
        settings = get_settings()
        is_mock = not self.is_live_configured()
        platform_addr = parseaddr(settings.RESEND_FROM_EMAIL if settings.RESEND_API_KEY else (settings.SMTP_FROM_EMAIL or settings.SMTP_USER))[1]
        return EmailDeliveryResult(
            provider_message_id=msg_id,
            sender_mode="MOCK" if is_mock else "PLATFORM_REPLY_TO",
            sent_from=platform_addr or creator.email,
        )

    @staticmethod
    def _build_from_header(base_from: str, custom_display_name: str | None) -> str:
        _, addr = parseaddr(base_from)
        target_addr = addr or base_from
        if custom_display_name:
            return formataddr((custom_display_name, target_addr))
        return base_from

    async def _send_via_resend(
        self,
        *,
        to_email: str,
        subject: str,
        body_text: str,
        from_name: str | None = None,
        reply_to: str | None = None,
    ) -> str:
        settings = get_settings()
        headers = {
            "Authorization": f"Bearer {settings.RESEND_API_KEY}",
            "Content-Type": "application/json",
        }
        payload: dict[str, object] = {
            "from": self._build_from_header(settings.RESEND_FROM_EMAIL, from_name),
            "to": [to_email],
            "subject": subject,
            "text": body_text,
        }
        if reply_to:
            payload["reply_to"] = reply_to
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

    async def _send_via_smtp(
        self,
        *,
        host: str,
        port: int,
        username: str,
        password: str,
        from_header: str,
        to_email: str,
        subject: str,
        body_text: str,
        reply_to: str | None = None,
    ) -> str:
        msg_id = f"smtp_{uuid.uuid4().hex[:12]}"

        def _send_sync() -> None:
            msg = EmailMessage()
            msg["Subject"] = subject
            msg["From"] = from_header
            msg["To"] = to_email
            if reply_to:
                msg["Reply-To"] = reply_to
            msg.set_content(body_text)

            with smtplib.SMTP(host, port, timeout=15) as server:
                server.starttls()
                server.login(username, password)
                server.send_message(msg)

        try:
            await asyncio.to_thread(_send_sync)
            return msg_id
        except Exception as exc:
            logger.error("SMTP email delivery failed: %s", type(exc).__name__)
            raise EmailSendError("SMTP email delivery failed") from exc
