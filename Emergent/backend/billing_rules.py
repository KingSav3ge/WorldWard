"""Pure billing rules shared by payments, commerce and the store. No database or Stripe calls.

Gift months claimed by someone who already pays for the plan through Stripe are banked in
`gift_days` on that entitlement. They start when the paid period ends (renewal keeps pushing
`expires_at` forward; cancellation or deletion fixes it), so the plan stays active until
`expires_at + gift_days`. Stripe webhooks only ever rewrite `expires_at`, never `gift_days`.
"""
import re
from datetime import datetime, timedelta, timezone
from typing import Optional

GIFT_DAYS_PER_MONTH = 365 / 12  # 12 gifted months = one full year
MONTH = re.compile(r"^\d{4}-(0[1-9]|1[0-2])$")


def gift_days(months: int) -> float:
    return GIFT_DAYS_PER_MONTH * int(months)


def days_between(start: datetime, end: datetime) -> float:
    """Exact (fractional) days, so carried-over gift time is never rounded down."""
    return max(0.0, (end - start).total_seconds() / 86400)


def plan_expiry(doc: Optional[dict]) -> Optional[datetime]:
    """When this entitlement really ends, including banked gift days. None means it never expires."""
    if not doc or not doc.get("expires_at"):
        return None
    return datetime.fromisoformat(doc["expires_at"]) + timedelta(days=max(0.0, float(doc.get("gift_days") or 0)))


def plan_active(doc: Optional[dict], now: Optional[datetime] = None) -> bool:
    if not doc:
        return False
    end = plan_expiry(doc)
    return end is None or end > (now or datetime.now(timezone.utc))


def paid_plan_running(doc: Optional[dict], now: Optional[datetime] = None) -> bool:
    """A Stripe subscription whose paid period has not ended: gift time must be banked, not overwrite it."""
    if not doc or doc.get("provider") != "stripe" or not doc.get("subscription_id") or doc.get("revoked"):
        return False
    exp = doc.get("expires_at")
    return bool(exp) and datetime.fromisoformat(exp) > (now or datetime.now(timezone.utc))


def charge_refund_status(amount_cents: int, amount_refunded_cents: int, fully_refunded: bool) -> tuple:
    """Status and refunded dollars for a Stripe charge.refunded event, without downgrading partials."""
    full = bool(fully_refunded) or (amount_cents > 0 and amount_refunded_cents >= amount_cents)
    return ("refunded" if full else "partially_refunded"), round((amount_refunded_cents or 0) / 100, 2)


def valid_month(value: str) -> bool:
    return bool(MONTH.match(value or ""))
