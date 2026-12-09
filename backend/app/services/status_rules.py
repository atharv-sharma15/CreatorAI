from datetime import date, datetime
from decimal import Decimal

from app.core.config import get_settings


def today_ist() -> date:
    return datetime.now(get_settings().timezone).date()


def calculate_paid_total(payments: list) -> Decimal:
    total = Decimal("0.00")
    for p in payments:
        if p.status == "PAID":
            total += Decimal(str(p.amount))
    return total.quantize(Decimal("0.01"))


def calculate_balance(amount: Decimal, paid_total: Decimal) -> Decimal:
    bal = Decimal(str(amount)) - paid_total
    if bal < Decimal("0.00"):
        return Decimal("0.00")
    return bal.quantize(Decimal("0.01"))


def calculate_status(
    *,
    is_cancelled: bool,
    amount: Decimal,
    paid_total: Decimal,
    due_date: date,
    today: date | None = None,
) -> str:
    ref_today = today or today_ist()
    if is_cancelled:
        return "CANCELLED"
    if paid_total >= Decimal(str(amount)):
        return "PAID"
    if ref_today > due_date:
        return "OVERDUE"
    if (due_date - ref_today).days <= 7:
        return "PAYMENT_PENDING"
    return "ACTIVE"


def calculate_overdue_days(status: str, due_date: date, today: date | None = None) -> int:
    if status != "OVERDUE":
        return 0
    ref_today = today or today_ist()
    return max(0, (ref_today - due_date).days)


def select_tier_for_dates(due_date: date, today: date | None = None) -> str | None:
    """Rule-based tone tier selection (Section 14). Returns None if >7 days before due date."""
    ref_today = today or today_ist()
    overdue_days = (ref_today - due_date).days

    if overdue_days > 15:
        return "FINAL"
    if overdue_days >= 8:
        return "ESCALATION"
    if overdue_days >= 4:
        return "FIRM"
    if overdue_days >= 1:
        return "SOFT"
    days_until_due = (due_date - ref_today).days
    if 0 <= days_until_due <= 7:
        return "DUE_SOON"
    return None


def decimal_to_number(value: Decimal) -> float | int:
    q = Decimal(str(value)).quantize(Decimal("0.01"))
    if q == q.to_integral():
        return int(q)
    return float(q)
