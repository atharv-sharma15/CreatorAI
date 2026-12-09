import json
import logging
from typing import Any

import httpx

from app.core.config import get_settings

logger = logging.getLogger(__name__)


class AIClientError(Exception):
    pass


class AIClient:
    """Thin async HTTP client for Claude (Anthropic) or OpenAI text generation."""

    async def generate_json(self, system_prompt: str, user_prompt: str) -> dict[str, Any]:
        settings = get_settings()
        provider = settings.AI_PROVIDER.strip().lower()

        if provider == "anthropic" and settings.ANTHROPIC_API_KEY:
            raw = await self._call_anthropic(system_prompt, user_prompt)
        elif provider == "openai" and settings.OPENAI_API_KEY:
            raw = await self._call_openai(system_prompt, user_prompt)
        elif settings.ANTHROPIC_API_KEY:
            raw = await self._call_anthropic(system_prompt, user_prompt)
        elif settings.OPENAI_API_KEY:
            raw = await self._call_openai(system_prompt, user_prompt)
        else:
            raise AIClientError("No AI provider API key configured")

        return self._parse_json(raw)

    async def _call_anthropic(self, system_prompt: str, user_prompt: str) -> str:
        settings = get_settings()
        headers = {
            "x-api-key": settings.ANTHROPIC_API_KEY,
            "anthropic-version": "2023-06-01",
            "content-type": "application/json",
        }
        payload = {
            "model": settings.ANTHROPIC_MODEL,
            "max_tokens": 400,
            "temperature": 0.4,
            "system": system_prompt,
            "messages": [{"role": "user", "content": user_prompt}],
        }
        try:
            async with httpx.AsyncClient(timeout=settings.AI_TIMEOUT_SECONDS) as client:
                resp = await client.post("https://api.anthropic.com/v1/messages", headers=headers, json=payload)
                resp.raise_for_status()
                data = resp.json()
                blocks = data.get("content", [])
                text_parts = [b.get("text", "") for b in blocks if b.get("type") == "text"]
                return "\n".join(text_parts).strip()
        except Exception as exc:
            logger.warning("Anthropic generation failed: %s", type(exc).__name__)
            raise AIClientError("Anthropic request failed") from exc

    async def _call_openai(self, system_prompt: str, user_prompt: str) -> str:
        settings = get_settings()
        headers = {
            "Authorization": f"Bearer {settings.OPENAI_API_KEY}",
            "Content-Type": "application/json",
        }
        payload = {
            "model": settings.OPENAI_MODEL,
            "max_tokens": 400,
            "temperature": 0.4,
            "response_format": {"type": "json_object"},
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
        }
        try:
            async with httpx.AsyncClient(timeout=settings.AI_TIMEOUT_SECONDS) as client:
                resp = await client.post(
                    "https://api.openai.com/v1/chat/completions",
                    headers=headers,
                    json=payload,
                )
                resp.raise_for_status()
                data = resp.json()
                return str(data["choices"][0]["message"]["content"]).strip()
        except Exception as exc:
            logger.warning("OpenAI generation failed: %s", type(exc).__name__)
            raise AIClientError("OpenAI request failed") from exc

    @staticmethod
    def _parse_json(raw: str) -> dict[str, Any]:
        cleaned = raw.strip()
        if cleaned.startswith("```"):
            lines = cleaned.splitlines()
            if lines and lines[0].startswith("```"):
                lines = lines[1:]
            if lines and lines[-1].strip() == "```":
                lines = lines[:-1]
            cleaned = "\n".join(lines).strip()
        try:
            parsed = json.loads(cleaned)
        except json.JSONDecodeError as exc:
            raise AIClientError("AI returned invalid JSON") from exc
        if not isinstance(parsed, dict):
            raise AIClientError("AI JSON payload must be an object")
        return parsed
