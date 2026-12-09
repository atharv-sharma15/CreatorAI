import logging
from dataclasses import dataclass
from typing import Any

from app.agents.prompts import SYSTEM_PROMPT, build_user_prompt
from app.agents.templates import render_fallback_template
from app.integrations.ai_client import AIClient, AIClientError

logger = logging.getLogger(__name__)


@dataclass
class DraftResult:
    subject: str | None
    message: str
    fallback_used: bool


class FollowUpAgent:
    """Single-responsibility agent: converts structured deal context into one follow-up message."""

    def __init__(self, ai_client: AIClient | None = None) -> None:
        self.ai_client = ai_client or AIClient()

    async def generate_draft(self, context: dict[str, Any]) -> DraftResult:
        channel = str(context["channel"])
        try:
            user_prompt = build_user_prompt(context)
            data = await self.ai_client.generate_json(SYSTEM_PROMPT, user_prompt)
            message = str(data.get("message") or "").strip()
            subject_raw = data.get("subject")
            subject = str(subject_raw).strip() if subject_raw is not None else None

            if not message:
                raise AIClientError("Empty message in AI response")
            if channel == "EMAIL" and not subject:
                raise AIClientError("Missing email subject in AI response")
            if channel == "WHATSAPP":
                subject = None

            return DraftResult(subject=subject, message=message, fallback_used=False)
        except Exception as exc:
            logger.info("Using template fallback for follow-up draft (%s)", type(exc).__name__)
            subject, message = render_fallback_template(context)
            return DraftResult(subject=subject, message=message, fallback_used=True)
