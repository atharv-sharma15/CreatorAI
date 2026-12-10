from datetime import datetime, timezone
from typing import Any
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.errors import AppError
from app.core.security import create_access_token, hash_password, verify_password
from app.integrations.google_auth import GoogleAuthVerifier, GoogleUserInfo
from app.models.user import User
from app.repositories.user_repo import UserRepository
from app.schemas.auth import (
    GoogleAuthRequest,
    LoginRequest,
    OTPRequest,
    OTPResendRequest,
    OTPVerifyRequest,
    ProfileUpdateRequest,
    RegisterRequest,
)
from app.services.otp_service import OTPService


class AuthService:
    def __init__(
        self,
        db: AsyncSession,
        google_verifier: GoogleAuthVerifier | None = None,
        otp_service: OTPService | None = None,
    ) -> None:
        self.db = db
        self.user_repo = UserRepository(db)
        self.google_verifier = google_verifier or GoogleAuthVerifier()
        self.otp_service = otp_service or OTPService()

    @staticmethod
    def _serialize_user(user: User, *, include_created_at: bool = False) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "id": str(user.id),
            "name": user.name,
            "email": user.email,
            "auth_provider": user.auth_provider,
            "avatar_url": user.avatar_url,
            "email_verified": bool(user.email_verified),
            "is_admin": bool(user.is_admin),
            "is_active": bool(user.is_active),
            "phone": user.phone,
            "upi_id": user.upi_id,
        }
        if include_created_at:
            payload["created_at"] = user.created_at.isoformat().replace("+00:00", "Z")
        return payload

    @staticmethod
    def _ensure_active(user: User) -> None:
        if not user.is_active:
            raise AppError(
                "ACCOUNT_DISABLED",
                "Your account has been disabled. Contact support for help.",
                status_code=403,
            )

    def _issue_session(self, user: User) -> dict[str, Any]:
        token, expires_in = create_access_token(user.id, user.email)
        return {
            "access_token": token,
            "token_type": "Bearer",
            "expires_in": expires_in,
            "user": self._serialize_user(user, include_created_at=True),
        }

    async def register(self, payload: RegisterRequest) -> dict[str, Any]:
        existing = await self.user_repo.get_by_email(payload.email)
        if existing is not None:
            raise AppError(
                error_code="EMAIL_ALREADY_EXISTS",
                message="An account with this email already exists.",
                status_code=409,
            )

        is_admin = payload.email.lower() in get_settings().admin_email_set
        password_hash = hash_password(payload.password)
        user = await self.user_repo.create(
            name=payload.name,
            email=payload.email,
            password_hash=password_hash,
            auth_provider="local",
            email_verified=False,
            is_admin=is_admin,
        )
        await self.db.commit()

        token, expires_in = create_access_token(user.id, user.email)
        return {
            "user": self._serialize_user(user, include_created_at=True),
            "access_token": token,
            "token_type": "Bearer",
            "expires_in": expires_in,
        }

    async def login(self, payload: LoginRequest) -> dict[str, Any]:
        user = await self.user_repo.get_by_email(payload.email)
        if user is None or not user.password_hash or not verify_password(payload.password, user.password_hash):
            raise AppError(
                error_code="INVALID_CREDENTIALS",
                message="Invalid email or password.",
                status_code=401,
            )

        self._ensure_active(user)

        if not user.is_admin and user.email.lower() in get_settings().admin_email_set:
            user.is_admin = True
            user.updated_at = datetime.now(timezone.utc)
            await self.db.commit()

        token, expires_in = create_access_token(user.id, user.email)
        return {
            "access_token": token,
            "token_type": "Bearer",
            "expires_in": expires_in,
            "user": self._serialize_user(user),
        }

    async def google_login(self, payload: GoogleAuthRequest) -> dict[str, Any]:
        settings = get_settings()

        if payload.id_token:
            g_info = await self.google_verifier.verify_id_token(payload.id_token)
        elif (
            payload.dev_email
            and settings.ENVIRONMENT == "development"
            and settings.DEV_MOCK_PROVIDERS
            and not settings.GOOGLE_CLIENT_ID
        ):
            name = (payload.dev_name or payload.dev_email.split("@")[0]).strip()
            g_info = GoogleUserInfo(
                sub=f"dev_google_{payload.dev_email}",
                email=payload.dev_email,
                name=name[:100],
                avatar_url=None,
                email_verified=True,
            )
        else:
            raise AppError(
                "INVALID_INPUT",
                "A valid Google ID token is required.",
                status_code=400,
            )

        user = await self.user_repo.get_by_google_sub(g_info.sub)
        if user is None:
            user = await self.user_repo.get_by_email(g_info.email)

        should_be_admin = g_info.email.lower() in settings.admin_email_set
        if user is None:
            user = await self.user_repo.create(
                name=g_info.name,
                email=g_info.email,
                password_hash=None,
                auth_provider="google",
                google_sub=g_info.sub,
                avatar_url=g_info.avatar_url,
                email_verified=not settings.OTP_REQUIRED_ON_GOOGLE_LOGIN,
                is_admin=should_be_admin,
            )
        else:
            self._ensure_active(user)
            user.google_sub = user.google_sub or g_info.sub
            user.avatar_url = g_info.avatar_url or user.avatar_url
            if should_be_admin and not user.is_admin:
                user.is_admin = True
            if user.auth_provider == "local" and user.password_hash is None:
                user.auth_provider = "google"
            user.updated_at = datetime.now(timezone.utc)

        await self.db.commit()

        if settings.OTP_REQUIRED_ON_GOOGLE_LOGIN:
            challenge = await self.otp_service.create_challenge(
                user_id=str(user.id),
                email=user.email,
                purpose="GOOGLE_LOGIN",
                channel="EMAIL",
            )
            challenge["user_preview"] = {
                "name": user.name,
                "email": user.email,
                "avatar_url": user.avatar_url,
            }
            return challenge

        session = self._issue_session(user)
        session["otp_required"] = False
        return session

    async def request_otp(self, payload: OTPRequest) -> dict[str, Any]:
        user = await self.user_repo.get_by_email(payload.email)
        if user is None:
            display_name = (payload.name or payload.email.split("@")[0]).strip()[:100]
            user = await self.user_repo.create(
                name=display_name,
                email=payload.email,
                password_hash=None,
                auth_provider="otp",
                email_verified=False,
                is_admin=(payload.email.lower() in get_settings().admin_email_set),
            )
            await self.db.commit()
        else:
            self._ensure_active(user)

        return await self.otp_service.create_challenge(
            user_id=str(user.id),
            email=user.email,
            purpose="EMAIL_OTP_LOGIN",
            channel=payload.channel,
            phone=payload.phone,
        )

    async def resend_otp(self, payload: OTPResendRequest) -> dict[str, Any]:
        return await self.otp_service.resend_challenge(payload.challenge_id)

    async def verify_otp(self, payload: OTPVerifyRequest) -> dict[str, Any]:
        record = await self.otp_service.verify_challenge(payload.challenge_id, payload.otp)
        user_id = UUID(str(record["user_id"]))
        user = await self.user_repo.get_by_id(user_id)
        if user is None:
            raise AppError("USER_NOT_FOUND", "User does not exist.", status_code=404)

        self._ensure_active(user)

        changed = False
        if not user.email_verified:
            user.email_verified = True
            changed = True
        if not user.is_admin and user.email.lower() in get_settings().admin_email_set:
            user.is_admin = True
            changed = True
        if changed:
            user.updated_at = datetime.now(timezone.utc)
            await self.db.commit()

        return self._issue_session(user)

    async def update_profile(self, user: User, payload: ProfileUpdateRequest) -> dict[str, Any]:
        updates = payload.model_dump(exclude_unset=True)
        for field_name, value in updates.items():
            setattr(user, field_name, value)
        user.updated_at = datetime.now(timezone.utc)
        await self.db.commit()
        await self.db.refresh(user)
        return self._serialize_user(user, include_created_at=True)

    @staticmethod
    def serialize_me(user: User) -> dict[str, Any]:
        return AuthService._serialize_user(user, include_created_at=True)
