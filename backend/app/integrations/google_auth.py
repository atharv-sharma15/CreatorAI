from dataclasses import dataclass
import logging

import httpx

from app.core.config import get_settings
from app.core.errors import AppError

logger = logging.getLogger(__name__)


@dataclass
class GoogleUserInfo:
    sub: str
    email: str
    name: str
    avatar_url: str | None
    email_verified: bool


class GoogleAuthVerifier:
    """Verifies Google Identity Services ID tokens against Google's tokeninfo endpoint."""

    TOKENINFO_URL = "https://oauth2.googleapis.com/tokeninfo"

    async def verify_id_token(self, id_token: str) -> GoogleUserInfo:
        settings = get_settings()
        if not settings.GOOGLE_CLIENT_ID:
            raise AppError(
                "GOOGLE_AUTH_NOT_CONFIGURED",
                "Google Sign-In is not configured on the server (missing GOOGLE_CLIENT_ID).",
                status_code=503,
            )

        try:
            async with httpx.AsyncClient(timeout=10) as client:
                resp = await client.get(self.TOKENINFO_URL, params={"id_token": id_token})
        except Exception as exc:
            logger.warning("Google token verification request failed: %s", type(exc).__name__)
            raise AppError(
                "GOOGLE_AUTH_FAILED",
                "Could not verify Google sign-in token.",
                status_code=502,
            ) from exc

        if resp.status_code != 200:
            raise AppError(
                "INVALID_GOOGLE_TOKEN",
                "Google sign-in token is invalid or expired.",
                status_code=401,
            )

        data = resp.json()
        aud = str(data.get("aud") or "")
        iss = str(data.get("iss") or "")
        email_verified = str(data.get("email_verified") or "").lower() == "true"
        email = str(data.get("email") or "").strip().lower()
        sub = str(data.get("sub") or "").strip()
        name = str(data.get("name") or "").strip()
        picture = str(data.get("picture") or "").strip() or None

        if aud != settings.GOOGLE_CLIENT_ID:
            raise AppError("INVALID_GOOGLE_TOKEN", "Google token audience mismatch.", status_code=401)
        if iss not in ("accounts.google.com", "https://accounts.google.com"):
            raise AppError("INVALID_GOOGLE_TOKEN", "Invalid Google token issuer.", status_code=401)
        if not email or not sub or not email_verified:
            raise AppError(
                "GOOGLE_EMAIL_UNVERIFIED",
                "Your Google account email must be verified to sign in.",
                status_code=401,
            )

        if not name:
            name = email.split("@")[0]

        return GoogleUserInfo(
            sub=sub,
            email=email,
            name=name[:100],
            avatar_url=picture,
            email_verified=True,
        )
