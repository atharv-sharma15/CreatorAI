from datetime import date
from decimal import Decimal

from app.services.status_rules import calculate_overdue_days, calculate_status, select_tier_for_dates


def test_status_lifecycle_rules():
    today = date(2027, 2, 1)

    assert (
        calculate_status(
            is_cancelled=False,
            amount=Decimal("50000"),
            paid_total=Decimal("0"),
            due_date=date(2027, 2, 20),
            today=today,
        )
        == "ACTIVE"
    )
    assert (
        calculate_status(
            is_cancelled=False,
            amount=Decimal("50000"),
            paid_total=Decimal("0"),
            due_date=date(2027, 2, 8),
            today=today,
        )
        == "PAYMENT_PENDING"
    )
    assert (
        calculate_status(
            is_cancelled=False,
            amount=Decimal("50000"),
            paid_total=Decimal("30000"),
            due_date=date(2027, 1, 31),
            today=today,
        )
        == "OVERDUE"
    )
    assert (
        calculate_status(
            is_cancelled=False,
            amount=Decimal("50000"),
            paid_total=Decimal("50000"),
            due_date=date(2027, 1, 31),
            today=today,
        )
        == "PAID"
    )
    assert (
        calculate_status(
            is_cancelled=True,
            amount=Decimal("50000"),
            paid_total=Decimal("0"),
            due_date=date(2027, 1, 31),
            today=today,
        )
        == "CANCELLED"
    )


def test_tier_selection_rules():
    due = date(2027, 1, 31)
    assert select_tier_for_dates(due, today=date(2027, 1, 20)) is None
    assert select_tier_for_dates(due, today=date(2027, 1, 24)) == "DUE_SOON"
    assert select_tier_for_dates(due, today=date(2027, 1, 31)) == "DUE_SOON"
    assert select_tier_for_dates(due, today=date(2027, 2, 1)) == "SOFT"
    assert select_tier_for_dates(due, today=date(2027, 2, 3)) == "SOFT"
    assert select_tier_for_dates(due, today=date(2027, 2, 4)) == "FIRM"
    assert select_tier_for_dates(due, today=date(2027, 2, 7)) == "FIRM"
    assert select_tier_for_dates(due, today=date(2027, 2, 8)) == "ESCALATION"
    assert select_tier_for_dates(due, today=date(2027, 2, 15)) == "ESCALATION"
    assert select_tier_for_dates(due, today=date(2027, 2, 16)) == "FINAL"
    assert calculate_overdue_days("OVERDUE", due, today=date(2027, 2, 5)) == 5
    assert calculate_overdue_days("PAID", due, today=date(2027, 2, 5)) == 0
