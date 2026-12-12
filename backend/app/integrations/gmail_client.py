import base64
import logging
from email.message import EmailMessage
from urllib.parse import urlencode

import httpx

from app.core.config import get_settings
from app.core.errors import AppError
from app.integrations.google_auth import GoogleUserInfo

logger = logging.getLogger(__name__)

GMAIL_AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
GMAIL_TOKEN_URL = "https://oauth2.googleapis.com/token"
GOOGLE_USERINFO_URL = "https://www.googleapis.com/oauth2/v2/userinfo"
GMAIL_SEND_URL = "https://gmail.googleapis.com/gmail/v1/users/me/messages/send"
GMAIL_SCOPES = "https://www.googleapis.com/auth/gmail.send https://www.googleapis.com/auth/userinfo.email"
UNIFIED_LOGIN_SCOPES = (
    "openid email profile https://www.googleapis.com/auth/gmail.send"
)


class GmailSendError(Exception):
    pass


class GmailClient:
    """Handles unified Google Login + Gmail Send OAuth and Gmail API delivery."""

    @staticmethod
    def is_oauth_configured() -> bool:
        settings = get_settings()
        return bool(settings.GOOGLE_CLIENT_ID and settings.GOOGLE_CLIENT_SECRET)

    @staticmethod
    def redirect_uri() -> str:
        settings = get_settings()
        return f"{settings.BACKEND_PUBLIC_URL.rstrip('/')}/api/v1/auth/gmail/callback"

    @staticmethod
    def login_redirect_uri() -> str:
        settings = get_settings()
        return f"{settings.BACKEND_PUBLIC_URL.rstrip('/')}/api/v1/auth/google/callback"

    @classmethod
    def build_google_login_url(cls, state: str) -> str:
        settings = get_settings()
        if not cls.is_oauth_configured():
            raise AppError(
                "GMAIL_OAUTH_NOT_CONFIGURED",
                "Unified Google OAuth requires GOOGLE_CLIENT_ID and GOOGLE_CLIENT_SECRET on the server.",
                status_code=503,
            )
        params: dict[str, str] = {
            "client_id": settings.GOOGLE_CLIENT_ID,
            "redirect_uri": cls.login_redirect_uri(),
            "response_type": "code",
            "scope": UNIFIED_LOGIN_SCOPES,
            "access_type": "offline",
            "prompt": "consent",
            "include_granted_scopes": "true",
            "state": state,
        }
        return f"{GMAIL_AUTH_URL}?{urlencode(params)}"

    @classmethod
    async def exchange_login_code(cls, code: str) -> tuple[GoogleUserInfo, str | None]:
        settings = get_settings()
        if not cls.is_oauth_configured():
            raise AppError("GMAIL_OAUTH_NOT_CONFIGURED", "Google OAuth is not configured.", status_code=503)

        async with httpx.AsyncClient(timeout=15) as client:
            token_resp = await client.post(
                GMAIL_TOKEN_URL,
                data={
                    "code": code,
                    "client_id": settings.GOOGLE_CLIENT_ID,
                    "client_secret": settings.GOOGLE_CLIENT_SECRET,
                    "redirect_uri": cls.login_redirect_uri(),
                    "grant_type": "authorization_code",
                },
            )
            if token_resp.status_code != 200:
                logger.error("Google OAuth login token exchange failed status=%s", token_resp.status_code)
                raise AppError("GOOGLE_AUTH_FAILED", "Could not complete Google sign-in.", status_code=502)

            token_data = token_resp.json()
            access_token = token_data.get("access_token")
            refresh_token = token_data.get("refresh_token")
            if not access_token:
                raise AppError("GOOGLE_AUTH_FAILED", "Google did not return an access token.", status_code=502)

            info_resp = await client.get(
                GOOGLE_USERINFO_URL,
                headers={"Authorization": f"Bearer {access_token}"},
            )
            if info_resp.status_code != 200:
                raise AppError("GOOGLE_AUTH_FAILED", "Could not read Google account profile.", status_code=502)

            info = info_resp.json()
            sub = str(info.get("id") or info.get("sub") or "").strip()
            email = str(info.get("email") or "").strip().lower()
            email_verified = bool(info.get("verified_email", True))
            name = str(info.get("name") or "").strip() or (email.split("@")[0] if email else "Creator")
            picture = str(info.get("picture") or "").strip() or None

            if not sub or not email or not email_verified:
                raise AppError(
                    "GOOGLE_EMAIL_UNVERIFIED",
                    "Your Google account email must be verified to sign in.",
                    status_code=401,
                )

            g_user = GoogleUserInfo(
                sub=sub,
                email=email,
                name=name[:100],
                avatar_url=picture,
                email_verified=True,
            )
            return g_user, (str(refresh_token) if refresh_token else None)

    @classmethod
    def build_connect_url(cls, state: str, login_hint: str | None = None) -> str:
        settings = get_settings()
        if not cls.is_oauth_configured():
            raise AppError(
                "GMAIL_OAUTH_NOT_CONFIGURED",
                "Gmail OAuth requires GOOGLE_CLIENT_ID and GOOGLE_CLIENT_SECRET on the server.",
                status_code=503,
            )
        params: dict[str, str] = {
            "client_id": settings.GOOGLE_CLIENT_ID,
            "redirect_uri": cls.redirect_uri(),
            "response_type": "code",
            "scope": GMAIL_SCOPES,
            "access_type": "offline",
            "prompt": "consent",
            "include_granted_scopes": "true",
            "state": state,
        }
        if login_hint:
            params["login_hint"] = login_hint
        return f"{GMAIL_AUTH_URL}?{urlencode(params)}"

    @classmethod
    async def exchange_code(cls, code: str) -> tuple[str, str]:
        settings = get_settings()
        if not cls.is_oauth_configured():
            raise AppError("GMAIL_OAUTH_NOT_CONFIGURED", "Gmail OAuth is not configured.", status_code=503)

        async with httpx.AsyncClient(timeout=15) as client:
            token_resp = await client.post(
                GMAIL_TOKEN_URL,
                data={
                    "code": code,
                    "client_id": settings.GOOGLE_CLIENT_ID,
                    "client_secret": settings.GOOGLE_CLIENT_SECRET,
                    "redirect_uri": cls.redirect_uri(),
                    "grant_type": "authorization_code",
                },
            )
            if token_resp.status_code != 200:
                logger.error("Gmail OAuth token exchange failed status=%s", token_resp.status_code)
                raise AppError("GMAIL_OAUTH_FAILED", "Could not connect Gmail account.", status_code=502)

            token_data = token_resp.json()
            access_token = token_data.get("access_token")
            refresh_token = token_data.get("refresh_token")
            if not access_token or not refresh_token:
                raise AppError(
                    "GMAIL_OAUTH_FAILED",
                    "Google did not grant offline send permission. Please try connecting again.",
                    status_code=400,
                )

            info_resp = await client.get(
                GOOGLE_USERINFO_URL,
                headers={"Authorization": f"Bearer {access_token}"},
            )
            if info_resp.status_code != 200:
                raise AppError("GMAIL_OAUTH_FAILED", "Could not read connected Gmail address.", status_code=502)

            email = str(info_resp.json().get("email") or "").strip().lower()
            if not email:
                raise AppError("GMAIL_OAUTH_FAILED", "No email returned from Google.", status_code=502)

            return str(refresh_token), email

    async def send_via_gmail_api(
        self,
        *,
        refresh_token: str,
        from_name: str,
        from_email: str,
        to_email: str,
        subject: str,
        body_text: str,
    ) -> str:
        settings = get_settings()
        if not self.is_oauth_configured():
            raise GmailSendError("Gmail OAuth is not configured on the server")

        try:
            async with httpx.AsyncClient(timeout=15) as client:
                token_resp = await client.post(
                    GMAIL_TOKEN_URL,
                    data={
                        "client_id": settings.GOOGLE_CLIENT_ID,
                        "client_secret": settings.GOOGLE_CLIENT_SECRET,
                        "refresh_token": refresh_token,
                        "grant_type": "refresh_token",
                    },
                )
                token_resp.raise_for_status()
                access_token = token_resp.json().get("access_token")
                if not access_token:
                    raise GmailSendError("Could not refresh Gmail access token")

                msg = EmailMessage()
                msg["To"] = to_email
                msg["From"] = f"{from_name} <{from_email}>" if from_name else from_email
                msg["Subject"] = subject
                msg.set_content(body_text)

                raw_b64 = base64.urlsafe_b64encode(msg.as_bytes()).decode("utf-8")
                send_resp = await client.post(
                    GMAIL_SEND_URL,
                    headers={
                        "Authorization": f"Bearer {access_token}",
                        "Content-Type": "application/json",
                    },
                    json={"raw": raw_b64},
                )
                send_resp.raise_for_status()
                msg_id = send_resp.json().get("id")
                if not msg_id:
                    raise GmailSendError("Gmail API returned no message id")
                return f"gmail_{msg_id}"
        except httpx.HTTPStatusError as exc:
            logger.error(
                "Gmail API send failed status=%s detail=%s",
                exc.response.status_code,
                exc.response.text[:200],
            )
            raise GmailSendError("Gmail API delivery failed") from exc
        except Exception as exc:
            logger.error("Gmail API send failed: %s", type(exc).__name__)
            raise GmailSendError("Gmail API delivery failed") from exc
