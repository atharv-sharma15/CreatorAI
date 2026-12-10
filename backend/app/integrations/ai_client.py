import json
import logging
from typing import Any

import httpx

from app.core.config import get_settings

logger = logging.getLogger(__name__)


class AIClientError(Exception):
    pass


class AIClient:
    """Thin async HTTP client for Claude (Anthropic), OpenAI, or Google Gemini text generation."""

    @staticmethod
    def get_status() -> dict[str, object]:
        settings = get_settings()
        pref = settings.AI_PROVIDER.strip().lower()
        has_anthropic = bool(settings.ANTHROPIC_API_KEY)
        has_openai = bool(settings.OPENAI_API_KEY)
        has_gemini = bool(settings.GEMINI_API_KEY)

        active_provider = "template_fallback"
        live_enabled = False
        active_model: str | None = None

        if pref == "none":
            active_provider = "template_fallback"
        elif pref == "anthropic" and has_anthropic:
            active_provider, live_enabled, active_model = "anthropic", True, settings.ANTHROPIC_MODEL
        elif pref == "openai" and has_openai:
            active_provider, live_enabled, active_model = "openai", True, settings.OPENAI_MODEL
        elif pref == "gemini" and has_gemini:
            active_provider, live_enabled, active_model = "gemini", True, settings.GEMINI_MODEL
        elif pref in ("auto", "anthropic", "openai", "gemini"):
            if has_anthropic:
                active_provider, live_enabled, active_model = "anthropic", True, settings.ANTHROPIC_MODEL
            elif has_openai:
                active_provider, live_enabled, active_model = "openai", True, settings.OPENAI_MODEL
            elif has_gemini:
                active_provider, live_enabled, active_model = "gemini", True, settings.GEMINI_MODEL

        return {
            "active_provider": active_provider,
            "live_enabled": live_enabled,
            "active_model": active_model,
            "anthropic_configured": has_anthropic,
            "openai_configured": has_openai,
            "gemini_configured": has_gemini,
        }

    async def generate_json(self, system_prompt: str, user_prompt: str) -> dict[str, Any]:
        settings = get_settings()
        provider = settings.AI_PROVIDER.strip().lower()

        if provider == "none":
            raise AIClientError("AI provider disabled; using template fallback")

        if provider == "anthropic" and settings.ANTHROPIC_API_KEY:
            raw = await self._call_anthropic(system_prompt, user_prompt)
        elif provider == "openai" and settings.OPENAI_API_KEY:
            raw = await self._call_openai(system_prompt, user_prompt)
        elif provider == "gemini" and settings.GEMINI_API_KEY:
            raw = await self._call_gemini(system_prompt, user_prompt)
        elif settings.ANTHROPIC_API_KEY:
            raw = await self._call_anthropic(system_prompt, user_prompt)
        elif settings.OPENAI_API_KEY:
            raw = await self._call_openai(system_prompt, user_prompt)
        elif settings.GEMINI_API_KEY:
            raw = await self._call_gemini(system_prompt, user_prompt)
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

    async def _call_gemini(self, system_prompt: str, user_prompt: str) -> str:
        settings = get_settings()
        candidates = list(
            dict.fromkeys(
                [
                    settings.GEMINI_MODEL,
                    "gemini-3.5-flash-lite",
                    "gemini-3.5-flash",
                    "gemini-3.1-flash-lite",
                ]
            )
        )
        base_gen_config: dict[str, Any] = {
            "temperature": 0.4,
            "maxOutputTokens": 2048,
            "responseMimeType": "application/json",
            "thinkingConfig": {"thinkingBudget": 0},
        }
        last_exc: Exception | None = None
        async with httpx.AsyncClient(timeout=settings.AI_TIMEOUT_SECONDS) as client:
            for model in candidates:
                url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
                payload = {
                    "system_instruction": {"parts": [{"text": system_prompt}]},
                    "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
                    "generationConfig": dict(base_gen_config),
                }
                try:
                    resp = await client.post(
                        url,
                        params={"key": settings.GEMINI_API_KEY},
                        json=payload,
                    )
                    if resp.status_code == 400 and "thinkingConfig" in resp.text:
                        payload["generationConfig"].pop("thinkingConfig", None)
                        resp = await client.post(
                            url,
                            params={"key": settings.GEMINI_API_KEY},
                            json=payload,
                        )
                    resp.raise_for_status()
                    data = resp.json()
                    cand_list = data.get("candidates") or []
                    parts = cand_list[0]["content"]["parts"]
                    text = "".join(
                        str(p.get("text", "")) for p in parts if not p.get("thought")
                    ).strip()
                    if not text:
                        text = "".join(str(p.get("text", "")) for p in parts).strip()
                    return text
                except httpx.HTTPStatusError as exc:
                    last_exc = exc
                    logger.warning(
                        "Gemini model=%s failed status=%s detail=%s",
                        model,
                        exc.response.status_code,
                        exc.response.text[:200].replace("\n", " "),
                    )
                except Exception as exc:
                    last_exc = exc
                    logger.warning("Gemini model=%s failed: %s", model, type(exc).__name__)
        raise AIClientError("Gemini request failed") from last_exc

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
