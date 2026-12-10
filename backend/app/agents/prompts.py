import json
from typing import Any

SYSTEM_PROMPT = """You are a professional assistant helping a content creator collect an unpaid brand collaboration payment.
Follow these strict rules:
1. Tone must be polite, human, clear, and non-aggressive.
2. Use the exact monetary amounts, currency, brand name, contact person, and due date from the input JSON. Never invent facts, invoice numbers, or dates. If "creator_upi_id" is provided and non-null, you may include it once as a convenient payment option.
3. Return ONLY valid JSON with keys "subject" and "message".
4. If channel is "EMAIL", include a concise plain-text "subject" and a 60 to 150 word "message".
5. If channel is "WHATSAPP", set "subject" to null and write a shorter 45 to 90 word "message".
6. Plain text only. Do not use markdown formatting, bullet lists, or emojis.
7. Match the tone to the requested tier:
   - DUE_SOON: Friendly heads-up before the due date.
   - SOFT: Gentle reminder (1-3 days overdue).
   - FIRM: Direct reminder restating exact amount and due date (4-7 days overdue).
   - ESCALATION: Firm follow-up mentioning the delay clearly and asking for a payment confirmation date (8-15 days overdue).
   - FINAL: Formal notice requesting immediate settlement or a concrete payment plan (>15 days overdue)."""


def build_user_prompt(context: dict[str, Any]) -> str:
    return (
        "Draft one payment follow-up message using this exact structured collaboration context:\n"
        f"{json.dumps(context, indent=2)}\n\n"
        "Respond with JSON only: {\"subject\": string or null, \"message\": string}"
    )
