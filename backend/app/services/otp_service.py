import hashlib
import hmac
import secrets
import time
import uuid
from typing import Any

from app.core.config import get_settings
from app.core.errors import AppError
from app.core.redis_client import cache_client
from app.integrations.email_client import EmailClient, EmailSendError
from app.integrations.whatsapp_client import WhatsAppClient, WhatsAppSendError


def _mask_email(email: str) -> str:
    local, _, domain = email.partition("@")
    if len(local) <= 2:
        masked_local = local[0] + "*" * max(1, len(local) - 1)
    else:
        masked_local = local[:2] + "*" * min(5, len(local) - 2)
    return f"{masked_local}@{domain}"


def _mask_phone(phone: str) -> str:
    if len(phone) <= 4:
        return "****"
    return f"{phone[:3]}****{phone[-3:]}"


class OTPService:
    """Generates, delivers, and verifies time-limited 6-digit OTP challenges."""

    def __init__(
        self,
        email_client: EmailClient | None = None,
        whatsapp_client: WhatsAppClient | None = None,
    ) -> None:
        self.email_client = email_client or EmailClient()
        self.whatsapp_client = whatsapp_client or WhatsAppClient()

    @staticmethod
    def _hash_otp(challenge_id: str, otp: str) -> str:
        secret = get_settings().JWT_SECRET_KEY.encode("utf-8")
        msg = f"{challenge_id}:{otp}".encode("utf-8")
        return hmac.new(secret, msg, hashlib.sha256).hexdigest()

    @staticmethod
    def _generate_code() -> str:
        return f"{secrets.randbelow(1_000_000):06d}"

    async def create_challenge(
        self,
        *,
        user_id: str,
        email: str,
        purpose: str = "LOGIN",
        channel: str = "EMAIL",
        phone: str | None = None,
    ) -> dict[str, Any]:
        settings = get_settings()
        challenge_id = str(uuid.uuid4())
        otp = self._generate_code()
        now_ts = int(time.time())

        record = {
            "user_id": user_id,
            "email": email,
            "phone": phone,
            "purpose": purpose,
            "channel": channel,
            "otp_hash": self._hash_otp(challenge_id, otp),
            "attempts": 0,
            "max_attempts": settings.OTP_MAX_ATTEMPTS,
            "created_at": now_ts,
            "last_sent_at": now_ts,
        }
        await cache_client.set_json(
            f"otp:challenge:{challenge_id}",
            record,
            ex=settings.OTP_EXPIRY_SECONDS,
        )

        delivery_mode = await self._deliver_otp(
            email=email,
            phone=phone,
            channel=channel,
            otp=otp,
            ttl_minutes=max(1, settings.OTP_EXPIRY_SECONDS // 60),
        )

        response: dict[str, Any] = {
            "otp_required": True,
            "challenge_id": challenge_id,
            "email": email,
            "masked_target": _mask_phone(phone) if channel == "WHATSAPP" and phone else _mask_email(email),
            "delivery_channel": channel,
            "delivery_mode": delivery_mode,
            "expires_in": settings.OTP_EXPIRY_SECONDS,
            "resend_cooldown": settings.OTP_RESEND_COOLDOWN_SECONDS,
        }

        if delivery_mode == "MOCK" and settings.ENVIRONMENT == "development" and settings.DEV_MOCK_PROVIDERS:
            response["dev_otp"] = otp

        return response

    async def resend_challenge(self, challenge_id: str) -> dict[str, Any]:
        settings = get_settings()
        key = f"otp:challenge:{challenge_id}"
        record = await cache_client.get_json(key)
        if record is None:
            raise AppError(
                "OTP_EXPIRED",
                "Verification code expired. Please restart login.",
                status_code=400,
            )

        now_ts = int(time.time())
        elapsed = now_ts - int(record.get("last_sent_at", 0))
        if elapsed < settings.OTP_RESEND_COOLDOWN_SECONDS:
            wait = settings.OTP_RESEND_COOLDOWN_SECONDS - elapsed
            raise AppError(
                "OTP_RESEND_COOLDOWN",
                f"Please wait {wait} seconds before requesting a new code.",
                status_code=429,
                headers={"Retry-After": str(wait)},
            )

        otp = self._generate_code()
        record["otp_hash"] = self._hash_otp(challenge_id, otp)
        record["attempts"] = 0
        record["last_sent_at"] = now_ts

        await cache_client.set_json(key, record, ex=settings.OTP_EXPIRY_SECONDS)

        channel = str(record.get("channel", "EMAIL"))
        email = str(record["email"])
        phone = record.get("phone")
        delivery_mode = await self._deliver_otp(
            email=email,
            phone=phone,
            channel=channel,
            otp=otp,
            ttl_minutes=max(1, settings.OTP_EXPIRY_SECONDS // 60),
        )

        response: dict[str, Any] = {
            "otp_required": True,
            "challenge_id": challenge_id,
            "email": email,
            "masked_target": _mask_phone(phone) if channel == "WHATSAPP" and phone else _mask_email(email),
            "delivery_channel": channel,
            "delivery_mode": delivery_mode,
            "expires_in": settings.OTP_EXPIRY_SECONDS,
            "resend_cooldown": settings.OTP_RESEND_COOLDOWN_SECONDS,
        }
        if delivery_mode == "MOCK" and settings.ENVIRONMENT == "development" and settings.DEV_MOCK_PROVIDERS:
            response["dev_otp"] = otp
        return response

    async def verify_challenge(self, challenge_id: str, otp: str) -> dict[str, Any]:
        key = f"otp:challenge:{challenge_id}"
        record = await cache_client.get_json(key)
        if record is None:
            raise AppError(
                "OTP_EXPIRED",
                "Verification code is invalid or has expired. Please request a new code.",
                status_code=400,
            )

        attempts = int(record.get("attempts", 0))
        max_attempts = int(record.get("max_attempts", 5))
        if attempts >= max_attempts:
            await cache_client.delete(key)
            raise AppError(
                "OTP_MAX_ATTEMPTS",
                "Too many incorrect attempts. Please request a new verification code.",
                status_code=429,
            )

        expected_hash = str(record["otp_hash"])
        provided_hash = self._hash_otp(challenge_id, otp.strip())

        if not hmac.compare_digest(expected_hash, provided_hash):
            attempts += 1
            record["attempts"] = attempts
            if attempts >= max_attempts:
                await cache_client.delete(key)
                raise AppError(
                    "OTP_MAX_ATTEMPTS",
                    "Too many incorrect attempts. Please request a new verification code.",
                    status_code=429,
                )
            await cache_client.set_json(key, record, ex=get_settings().OTP_EXPIRY_SECONDS)
            remaining = max_attempts - attempts
            raise AppError(
                "INVALID_OTP",
                f"Invalid OTP code. {remaining} attempt{'s' if remaining != 1 else ''} remaining.",
                status_code=401,
                errors=[{"field": "otp", "message": "Incorrect 6-digit verification code."}],
            )

        await cache_client.delete(key)
        return record

    async def _deliver_otp(
        self,
        *,
        email: str,
        phone: str | None,
        channel: str,
        otp: str,
        ttl_minutes: int,
    ) -> str:
        message = (
            f"Your CreatorPay AI verification code is: {otp}\n\n"
            f"This code expires in {ttl_minutes} minutes. Never share this code with anyone."
        )

        if channel == "WHATSAPP":
            if not phone:
                raise AppError("MISSING_CONTACT_PHONE", "Phone number is required for WhatsApp OTP.", status_code=422)
            try:
                result = await self.whatsapp_client.send_whatsapp_detailed(to_phone=phone, body_text=message)
                return result.delivery_mode
            except WhatsAppSendError as exc:
                raise AppError("WHATSAPP_SEND_FAILED", "Could not send WhatsApp OTP.", status_code=502) from exc

        try:
            await self.email_client.send_email(
                to_email=email,
                subject=f"{otp} is your CreatorPay AI login code",
                body_text=message,
            )
            return "LIVE" if EmailClient.is_live_configured() else "MOCK"
        except EmailSendError as exc:
            raise AppError("EMAIL_SEND_FAILED", "Could not send OTP email.", status_code=502) from exc
