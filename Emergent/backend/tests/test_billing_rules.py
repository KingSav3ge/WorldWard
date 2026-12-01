# Pure billing rules (no server, database or Stripe): partial refunds, banked gift days, month format.
from datetime import datetime, timedelta, timezone

from billing_rules import (charge_refund_status, gift_days, paid_plan_running, plan_active, plan_expiry,
                           valid_month)

NOW = datetime(2026, 11, 28, 12, 0, tzinfo=timezone.utc)


def iso(days):
    return (NOW + timedelta(days=days)).isoformat()


def test_partial_refund_is_not_downgraded_to_refunded():
    assert charge_refund_status(299, 239, False) == ("partially_refunded", 2.39)
    assert charge_refund_status(299, 299, False) == ("refunded", 2.99)
    assert charge_refund_status(299, 100, True) == ("refunded", 1.0)


def test_banked_gift_days_extend_after_the_paid_period():
    paid = {"provider": "stripe", "subscription_id": "sub_1", "expires_at": iso(10)}
    assert paid_plan_running(paid, NOW)
    banked = {**paid, "gift_days": gift_days(2)}
    assert plan_expiry(banked) == NOW + timedelta(days=10 + 365 / 6)
    # Stripe deletes the subscription: expires_at becomes now, the gift days still run.
    ended = {**banked, "expires_at": iso(0)}
    assert plan_active(ended, NOW + timedelta(days=60.8))
    assert not plan_active(ended, NOW + timedelta(days=60.9))


def test_gift_or_revoked_or_expired_plans_are_not_paid_plans():
    assert not paid_plan_running({"provider": "gift", "expires_at": iso(10)}, NOW)
    assert not paid_plan_running({"provider": "stripe", "subscription_id": "s", "expires_at": iso(10), "revoked": True}, NOW)
    assert not paid_plan_running({"provider": "stripe", "subscription_id": "s", "expires_at": iso(-1)}, NOW)
    assert plan_active({"expires_at": None}, NOW)
    assert not plan_active(None, NOW)


def test_statement_month_format():
    assert valid_month("2026-11") and valid_month("2027-01")
    assert not valid_month("2026-13") and not valid_month("2026/11") and not valid_month("26-11-1")
