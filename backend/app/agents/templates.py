from typing import Any


def _format_money(amount: float, currency: str) -> str:
    symbol = "₹" if currency.upper() == "INR" else f"{currency.upper()} "
    if amount.is_integer():
        return f"{symbol}{int(amount):,}"
    return f"{symbol}{amount:,.2f}"


EMAIL_TEMPLATES: dict[str, tuple[str, str]] = {
    "DUE_SOON": (
        "Upcoming payment reminder for {brand_name} collaboration",
        (
            "Hi {contact_person},\n\n"
            "I hope you are doing well. This is a friendly heads-up that the payment of {balance_formatted} "
            "for our {brand_name} collaboration is coming due on {due_date}. "
            "Please let me know if any additional details are needed from my side to keep everything on track.\n\n"
            "Best,\n{creator_name}"
        ),
    ),
    "SOFT": (
        "Quick reminder about the {brand_name} collaboration payment",
        (
            "Hi {contact_person},\n\n"
            "I hope you are doing well. I wanted to gently check in on the pending payment of {balance_formatted} "
            "for the {brand_name} collaboration, which was due on {due_date}. "
            "Could you please share a quick update on when this is expected to be processed? Thank you.\n\n"
            "Best,\n{creator_name}"
        ),
    ),
    "FIRM": (
        "Following up on the {brand_name} collaboration payment",
        (
            "Hi {contact_person},\n\n"
            "I hope your week is going well. I am following up on the outstanding balance of {balance_formatted} "
            "(out of {amount_formatted}) for the {brand_name} collaboration, which was due on {due_date} "
            "and is now {overdue_days} days past due. "
            "Please confirm the expected payment date at your earliest convenience.\n\n"
            "Best regards,\n{creator_name}"
        ),
    ),
    "ESCALATION": (
        "Overdue payment notice: {brand_name} collaboration",
        (
            "Hi {contact_person},\n\n"
            "I am reaching out again regarding the overdue payment of {balance_formatted} for our {brand_name} "
            "collaboration, originally due on {due_date}. It is now {overdue_days} days overdue, and I have not yet "
            "received confirmation of transfer. I would appreciate it if you could prioritize this with the accounts "
            "team and share a confirmed release date.\n\n"
            "Regards,\n{creator_name}"
        ),
    ),
    "FINAL": (
        "Final payment follow-up: {brand_name} collaboration",
        (
            "Hi {contact_person},\n\n"
            "This is a formal follow-up regarding the unpaid balance of {balance_formatted} for the {brand_name} "
            "collaboration, which was due on {due_date} and is now {overdue_days} days overdue. "
            "Please arrange full settlement or confirm a clear payment schedule within the next three business days "
            "so we can close this matter smoothly.\n\n"
            "Sincerely,\n{creator_name}"
        ),
    ),
}

WHATSAPP_TEMPLATES: dict[str, str] = {
    "DUE_SOON": (
        "Hi {contact_person}, hope you are doing well. Just a friendly reminder that the {balance_formatted} "
        "payment for our {brand_name} collaboration is due on {due_date}. Let me know if anything is needed "
        "from my side. Thanks, {creator_name}"
    ),
    "SOFT": (
        "Hi {contact_person}, hope you are well. Checking in gently on the {balance_formatted} payment for the "
        "{brand_name} collaboration that was due on {due_date}. Could you share a quick update when convenient? "
        "Thanks, {creator_name}"
    ),
    "FIRM": (
        "Hi {contact_person}, following up on the pending {balance_formatted} payment for the {brand_name} "
        "collaboration due on {due_date} (now {overdue_days} days overdue). Could you please confirm the payment "
        "release date? Thanks, {creator_name}"
    ),
    "ESCALATION": (
        "Hi {contact_person}, following up again on the overdue {balance_formatted} balance for our {brand_name} "
        "collaboration (due {due_date}, {overdue_days} days overdue). Please check with the accounts team and "
        "confirm when the transfer will be processed. Regards, {creator_name}"
    ),
    "FINAL": (
        "Hi {contact_person}, this is a formal reminder that {balance_formatted} for the {brand_name} "
        "collaboration (due {due_date}, {overdue_days} days overdue) remains unpaid. Please confirm immediate "
        "payment or a clear payment schedule within three business days. Regards, {creator_name}"
    ),
}


def render_fallback_template(context: dict[str, Any]) -> tuple[str | None, str]:
    tier = str(context["tier"])
    channel = str(context["channel"])
    currency = str(context.get("currency", "INR"))
    fmt = {
        **context,
        "amount_formatted": _format_money(float(context["amount"]), currency),
        "balance_formatted": _format_money(float(context["balance"]), currency),
    }

    if channel == "EMAIL":
        subject_tpl, body_tpl = EMAIL_TEMPLATES[tier]
        return subject_tpl.format(**fmt), body_tpl.format(**fmt)
    if channel == "WHATSAPP":
        body_tpl = WHATSAPP_TEMPLATES[tier]
        return None, body_tpl.format(**fmt)
    raise ValueError(f"Unsupported channel: {channel}")
