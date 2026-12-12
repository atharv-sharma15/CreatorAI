import re
from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

PHONE_RE = re.compile(r"^\+?\d{8,20}$")
UPI_RE = re.compile(r"^[a-zA-Z0-9.\-_]{2,64}@[a-zA-Z0-9]{2,32}$")


class RegisterRequest(BaseModel):
    name: str = Field(..., min_length=2, max_length=100)
    email: EmailStr = Field(..., max_length=255)
    password: str = Field(..., min_length=8, max_length=72)

    @field_validator("name")
    @classmethod
    def clean_name(cls, v: str) -> str:
        cleaned = v.strip()
        if len(cleaned) < 2:
            raise ValueError("Name must be at least 2 characters.")
        return cleaned

    @field_validator("email")
    @classmethod
    def normalize_email(cls, v: EmailStr) -> str:
        return str(v).strip().lower()

    @field_validator("password")
    @classmethod
    def validate_password(cls, v: str) -> str:
        if not re.search(r"[A-Za-z]", v) or not re.search(r"\d", v):
            raise ValueError("Password must include at least one letter and one number.")
        return v


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(..., min_length=1, max_length=72)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, v: EmailStr) -> str:
        return str(v).strip().lower()


class GoogleAuthRequest(BaseModel):
    id_token: str | None = Field(default=None, min_length=10)
    dev_email: EmailStr | None = None
    dev_name: str | None = Field(default=None, min_length=2, max_length=100)

    @field_validator("dev_email")
    @classmethod
    def normalize_dev_email(cls, v: EmailStr | None) -> str | None:
        if v is None:
            return None
        return str(v).strip().lower()


class GoogleHandoffRequest(BaseModel):
    ticket: str = Field(..., min_length=16, max_length=128)


class OTPRequest(BaseModel):
    email: EmailStr
    name: str | None = Field(default=None, min_length=2, max_length=100)
    channel: Literal["EMAIL", "WHATSAPP"] = "EMAIL"
    phone: str | None = Field(default=None, max_length=20)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, v: EmailStr) -> str:
        return str(v).strip().lower()


class OTPVerifyRequest(BaseModel):
    challenge_id: str = Field(..., min_length=8, max_length=100)
    otp: str = Field(..., min_length=6, max_length=6, pattern=r"^\d{6}$")


class OTPResendRequest(BaseModel):
    challenge_id: str = Field(..., min_length=8, max_length=100)


class ProfileUpdateRequest(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=100)
    phone: str | None = Field(default=None, max_length=20)
    upi_id: str | None = Field(default=None, max_length=120)

    @field_validator("name")
    @classmethod
    def clean_name(cls, v: str | None) -> str | None:
        if v is None:
            return None
        cleaned = v.strip()
        if len(cleaned) < 2:
            raise ValueError("Name must be at least 2 characters.")
        return cleaned

    @field_validator("phone")
    @classmethod
    def clean_phone(cls, v: str | None) -> str | None:
        if v is None or not v.strip():
            return None
        cleaned = v.strip().replace(" ", "").replace("-", "")
        if not PHONE_RE.match(cleaned):
            raise ValueError("Enter a valid phone number (8-20 digits, optional +).")
        return cleaned

    @field_validator("upi_id")
    @classmethod
    def clean_upi(cls, v: str | None) -> str | None:
        if v is None or not v.strip():
            return None
        cleaned = v.strip()
        if not UPI_RE.match(cleaned):
            raise ValueError("Enter a valid UPI ID (e.g. name@okaxis).")
        return cleaned


class PersonalSMTPRequest(BaseModel):
    smtp_host: str = Field(default="smtp.gmail.com", min_length=3, max_length=255)
    smtp_port: int = Field(default=587, ge=1, le=65535)
    smtp_user: EmailStr = Field(..., max_length=255)
    smtp_password: str = Field(..., min_length=4, max_length=255)

    @field_validator("smtp_host")
    @classmethod
    def clean_host(cls, v: str) -> str:
        return v.strip().lower()

    @field_validator("smtp_user")
    @classmethod
    def normalize_smtp_user(cls, v: EmailStr) -> str:
        return str(v).strip().lower()

    @field_validator("smtp_password")
    @classmethod
    def clean_password(cls, v: str) -> str:
        return v.replace(" ", "").strip()


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    email: str
    auth_provider: str = "local"
    avatar_url: str | None = None
    email_verified: bool = False
    is_admin: bool = False
    is_active: bool = True
    phone: str | None = None
    upi_id: str | None = None
    created_at: datetime | None = None


class AuthResponse(BaseModel):
    access_token: str
    token_type: str = "Bearer"
    expires_in: int
    user: UserResponse
