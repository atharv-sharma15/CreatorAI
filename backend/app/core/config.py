from functools import lru_cache
from zoneinfo import ZoneInfo

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_NAME: str = "CreatorPay AI"
    ENVIRONMENT: str = "development"
    DEBUG: bool = False
    LOG_LEVEL: str = "INFO"

    DATABASE_URL: str = "sqlite+aiosqlite:///./creatorpay.db"
    REDIS_URL: str = "memory://"

    JWT_SECRET_KEY: str = "change-me-to-a-strong-256-bit-secret-key-in-production-32bytes"
    JWT_ALGORITHM: str = "HS256"
    JWT_EXPIRE_SECONDS: int = 86400
    BCRYPT_ROUNDS: int = 12

    # Google OAuth & OTP Auth
    GOOGLE_CLIENT_ID: str = ""
    GOOGLE_CLIENT_SECRET: str = ""
    BACKEND_PUBLIC_URL: str = "http://localhost:8000"
    FRONTEND_PUBLIC_URL: str = "http://localhost:3000"
    OTP_EXPIRY_SECONDS: int = 300
    OTP_MAX_ATTEMPTS: int = 5
    OTP_RESEND_COOLDOWN_SECONDS: int = 30
    OTP_REQUIRED_ON_GOOGLE_LOGIN: bool = True

    # Comma-separated emails that automatically get admin panel access
    ADMIN_EMAILS: str = ""

    CORS_ORIGINS: str = "http://localhost:3000,http://127.0.0.1:3000"
    APP_TIMEZONE: str = "Asia/Kolkata"

    AI_PROVIDER: str = "auto"
    ANTHROPIC_API_KEY: str = ""
    ANTHROPIC_MODEL: str = "claude-3-5-haiku-latest"
    OPENAI_API_KEY: str = ""
    OPENAI_MODEL: str = "gpt-4o-mini"
    GEMINI_API_KEY: str = ""
    GEMINI_MODEL: str = "gemini-3.5-flash"
    AI_TIMEOUT_SECONDS: int = 15

    # Email (Resend or optional SMTP)
    RESEND_API_KEY: str = ""
    RESEND_FROM_EMAIL: str = "CreatorPay AI <onboarding@resend.dev>"
    SMTP_HOST: str = ""
    SMTP_PORT: int = 587
    SMTP_USER: str = ""
    SMTP_PASSWORD: str = ""
    SMTP_FROM_EMAIL: str = ""

    # WhatsApp ("auto", "meta", "twilio", or "mock")
    WHATSAPP_PROVIDER: str = "auto"
    META_WHATSAPP_TOKEN: str = ""
    META_WHATSAPP_PHONE_NUMBER_ID: str = ""
    META_WHATSAPP_API_VERSION: str = "v21.0"

    TWILIO_ACCOUNT_SID: str = ""
    TWILIO_AUTH_TOKEN: str = ""
    TWILIO_WHATSAPP_FROM: str = "whatsapp:+14155238886"

    DEV_MOCK_PROVIDERS: bool = False

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.CORS_ORIGINS.split(",") if origin.strip()]

    @property
    def admin_email_set(self) -> set[str]:
        return {email.strip().lower() for email in self.ADMIN_EMAILS.split(",") if email.strip()}

    @property
    def timezone(self) -> ZoneInfo:
        return ZoneInfo(self.APP_TIMEZONE)


@lru_cache
def get_settings() -> Settings:
    return Settings()
