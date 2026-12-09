from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field, field_validator

FollowUpChannel = Literal["EMAIL", "WHATSAPP"]
FollowUpTier = Literal["DUE_SOON", "SOFT", "FIRM", "ESCALATION", "FINAL"]
FollowUpStatus = Literal["DRAFT", "SENT", "DISCARDED", "FAILED"]


class FollowUpGenerateRequest(BaseModel):
    collaboration_id: UUID
    channel: FollowUpChannel
    tier: FollowUpTier | None = None


class FollowUpUpdateRequest(BaseModel):
    subject: str | None = Field(default=None, max_length=200)
    edited_message: str | None = Field(default=None, min_length=1, max_length=4000)

    @field_validator("subject")
    @classmethod
    def clean_subject(cls, v: str | None) -> str | None:
        if v is None:
            return None
        return v.strip() or None

    @field_validator("edited_message")
    @classmethod
    def clean_message(cls, v: str | None) -> str | None:
        if v is None:
            return None
        cleaned = v.strip()
        if not cleaned:
            raise ValueError("Edited message cannot be empty.")
        return cleaned


class FollowUpResponse(BaseModel):
    id: UUID
    collaboration_id: UUID
    channel: str
    tier: str
    subject: str | None = None
    generated_message: str
    edited_message: str | None = None
    status: str
    provider_message_id: str | None = None
    error_message: str | None = None
    fallback_used: bool | None = None
    sent_at: datetime | None = None
    created_at: datetime
    updated_at: datetime
