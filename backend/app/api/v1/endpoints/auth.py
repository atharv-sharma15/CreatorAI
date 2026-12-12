from fastapi import APIRouter, Depends, Query, Request, status
from fastapi.responses import RedirectResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.deps import get_client_ip, get_current_user
from app.core.config import get_settings
from app.core.errors import AppError
from app.core.rate_limit import enforce_rate_limit
from app.db.session import get_db
from app.integrations.gmail_client import GmailClient
from app.models.user import User
from app.schemas.auth import (
    GoogleAuthRequest,
    GoogleHandoffRequest,
    LoginRequest,
    OTPRequest,
    OTPResendRequest,
    OTPVerifyRequest,
    PersonalSMTPRequest,
    ProfileUpdateRequest,
    RegisterRequest,
)
from app.schemas.common import success_response
from app.services.auth_service import AuthService

router = APIRouter(prefix="/auth", tags=["Auth"])


@router.get("/providers", status_code=status.HTTP_200_OK)
async def auth_providers() -> dict:
    settings = get_settings()
    return success_response(
        "Auth providers fetched successfully.",
        {
            "google_enabled": bool(settings.GOOGLE_CLIENT_ID),
            "google_oauth_unified": GmailClient.is_oauth_configured(),
            "google_client_id": settings.GOOGLE_CLIENT_ID or None,
            "otp_required_on_google": settings.OTP_REQUIRED_ON_GOOGLE_LOGIN,
            "dev_mock_enabled": bool(settings.ENVIRONMENT == "development" and settings.DEV_MOCK_PROVIDERS),
        },
    )


@router.post("/register", status_code=status.HTTP_201_CREATED)
async def register(
    payload: RegisterRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
) -> dict:
    await enforce_rate_limit("auth", get_client_ip(request), limit=10, window_seconds=60)
    data = await AuthService(db).register(payload)
    return success_response("Account created successfully.", data)


@router.post("/login", status_code=status.HTTP_200_OK)
async def login(
    payload: LoginRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
) -> dict:
    await enforce_rate_limit("auth", get_client_ip(request), limit=10, window_seconds=60)
    data = await AuthService(db).login(payload)
    return success_response("Logged in successfully.", data)


@router.post("/google", status_code=status.HTTP_200_OK)
async def google_login(
    payload: GoogleAuthRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
) -> dict:
    await enforce_rate_limit("auth", get_client_ip(request), limit=10, window_seconds=60)
    data = await AuthService(db).google_login(payload)
    msg = (
        "Google identity verified. Enter the 6-digit OTP to finish signing in."
        if data.get("otp_required")
        else "Logged in with Google successfully."
    )
    return success_response(msg, data)


@router.get("/google/start")
async def google_oauth_start(
    db: AsyncSession = Depends(get_db),
) -> RedirectResponse:
    auth_url = await AuthService(db).start_google_oauth_login()
    return RedirectResponse(url=auth_url)


@router.get("/google/callback")
async def google_oauth_callback(
    state: str | None = Query(default=None),
    code: str | None = Query(default=None),
    error: str | None = Query(default=None),
    db: AsyncSession = Depends(get_db),
) -> RedirectResponse:
    frontend = get_settings().FRONTEND_PUBLIC_URL.rstrip("/")
    if error or not state or not code:
        return RedirectResponse(url=f"{frontend}/login?oauth_error=cancelled")
    try:
        ticket = await AuthService(db).complete_google_oauth_login(state=state, code=code)
        return RedirectResponse(url=f"{frontend}/login?oauth_ticket={ticket}")
    except AppError as exc:
        err_code = "disabled" if exc.error_code == "ACCOUNT_DISABLED" else "failed"
        return RedirectResponse(url=f"{frontend}/login?oauth_error={err_code}")


@router.post("/google/handoff", status_code=status.HTTP_200_OK)
async def google_oauth_handoff(
    payload: GoogleHandoffRequest,
    db: AsyncSession = Depends(get_db),
) -> dict:
    data = await AuthService(db).exchange_google_handoff(payload.ticket)
    msg = (
        "Google identity verified. Enter the 6-digit OTP to finish signing in."
        if data.get("otp_required")
        else "Logged in with Google successfully."
    )
    return success_response(msg, data)


@router.post("/otp/request", status_code=status.HTTP_200_OK)
async def request_otp(
    payload: OTPRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
) -> dict:
    await enforce_rate_limit("auth_otp_req", get_client_ip(request), limit=10, window_seconds=60)
    data = await AuthService(db).request_otp(payload)
    return success_response("Verification OTP sent successfully.", data)


@router.post("/otp/resend", status_code=status.HTTP_200_OK)
async def resend_otp(
    payload: OTPResendRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
) -> dict:
    await enforce_rate_limit("auth_otp_req", get_client_ip(request), limit=10, window_seconds=60)
    data = await AuthService(db).resend_otp(payload)
    return success_response("New verification OTP sent.", data)


@router.post("/otp/verify", status_code=status.HTTP_200_OK)
async def verify_otp(
    payload: OTPVerifyRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
) -> dict:
    await enforce_rate_limit("auth_otp_verify", get_client_ip(request), limit=15, window_seconds=60)
    data = await AuthService(db).verify_otp(payload)
    return success_response("OTP verified. Logged in successfully.", data)


@router.get("/me", status_code=status.HTTP_200_OK)
async def me(current_user: User = Depends(get_current_user)) -> dict:
    data = AuthService.serialize_me(current_user)
    return success_response("User fetched successfully.", data)


@router.put("/me", status_code=status.HTTP_200_OK)
async def update_me(
    payload: ProfileUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    data = await AuthService(db).update_profile(current_user, payload)
    return success_response("Profile updated successfully.", data)


@router.get("/gmail/connect-url", status_code=status.HTTP_200_OK)
async def gmail_connect_url(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    data = await AuthService(db).start_gmail_connect(current_user)
    return success_response("Gmail OAuth URL generated.", data)


@router.get("/gmail/callback")
async def gmail_callback(
    state: str | None = Query(default=None),
    code: str | None = Query(default=None),
    error: str | None = Query(default=None),
    db: AsyncSession = Depends(get_db),
) -> RedirectResponse:
    frontend = get_settings().FRONTEND_PUBLIC_URL.rstrip("/")
    if error or not state or not code:
        return RedirectResponse(url=f"{frontend}/settings?gmail=error")
    try:
        await AuthService(db).complete_gmail_connect(state=state, code=code)
        return RedirectResponse(url=f"{frontend}/settings?gmail=connected")
    except AppError:
        return RedirectResponse(url=f"{frontend}/settings?gmail=error")


@router.delete("/gmail/disconnect", status_code=status.HTTP_200_OK)
async def gmail_disconnect(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    data = await AuthService(db).disconnect_gmail(current_user)
    return success_response("Gmail disconnected.", data)


@router.put("/email-sender", status_code=status.HTTP_200_OK)
async def connect_email_sender(
    payload: PersonalSMTPRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    data = await AuthService(db).connect_personal_smtp(current_user, payload)
    return success_response("Personal email sender connected and verified.", data)


@router.delete("/email-sender", status_code=status.HTTP_200_OK)
async def disconnect_email_sender(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    data = await AuthService(db).disconnect_personal_smtp(current_user)
    return success_response("Personal email sender disconnected.", data)
