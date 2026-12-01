# Iteration 14 helper: emails.send_plan_ending_reminders selection logic, in-process with stubbed sends.
# Aborts if any non-test entitlement would be touched. Prints a JSON result.
import asyncio
import json
import sys
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import emails  # noqa: E402
from billing_rules import plan_expiry  # noqa: E402
from db import db, now_iso  # noqa: E402

ITEM = "sub-elevenlabs-narration"
SENT = []
MINE = set()


async def _stub(*, to, subject, html):
    emails._assert_safe_email(subject, html)  # guardrail still checked
    SENT.append({"to": to, "subject": subject, "html": html})
    return "stub-id" if to in MINE else None

emails.send_email = _stub


async def main():
    now = datetime.now(timezone.utc)
    async for e in db.entitlements.find({"kind": "subscription", "cancelled": True, "revoked": {"$ne": True}}, {"_id": 0}):
        end = plan_expiry(e)
        if end and now < end <= now + timedelta(days=3) and e.get("ending_reminded_for") != end.isoformat():
            print("RESULT " + json.dumps({"abort": f"foreign due entitlement {e['user_id']}"}))
            return
    cases = {
        "due_cancelled": {"cancelled": True, "provider": "stripe", "expires_at": (now + timedelta(days=2)).isoformat()},
        "due_gift_days": {"cancelled": True, "provider": "stripe", "expires_at": (now - timedelta(days=1)).isoformat(), "gift_days": 3},
        "due_gift": {"cancelled": True, "provider": "gift", "expires_at": (now + timedelta(hours=10)).isoformat()},
        "renewing": {"cancelled": False, "provider": "stripe", "expires_at": (now + timedelta(days=2)).isoformat()},
        "expired": {"cancelled": True, "provider": "stripe", "expires_at": (now - timedelta(hours=2)).isoformat()},
        "far": {"cancelled": True, "provider": "stripe", "expires_at": (now + timedelta(days=5)).isoformat()},
        "revoked": {"cancelled": True, "revoked": True, "provider": "stripe", "expires_at": (now + timedelta(days=1)).isoformat()},
    }
    uids, out = {}, {}
    try:
        for name, extra in cases.items():
            uid = f"user_TEST_{uuid.uuid4().hex[:8]}"
            email = f"delivered+pe{uuid.uuid4().hex[:6]}@resend.dev"
            MINE.add(email)
            uids[name] = (uid, email)
            await db.users.insert_one({"user_id": uid, "email": email, "name": f"TEST_{name}", "created_at": now_iso()})
            await db.entitlements.insert_one({"user_id": uid, "item_id": ITEM, "kind": "subscription", "title": "Narrator Plan",
                                              "revoked": False, **extra})
        n1 = await emails.send_plan_ending_reminders("https://example.test")
        by = {s["to"]: s for s in SENT}
        out["sent_count"] = n1
        out["recipients"] = sorted(k for k, (_, em) in uids.items() if em in by)
        out["gift_wording"] = "gifted Narrator Plan time" in by.get(uids["due_gift"][1], {}).get("html", "")
        out["gift_days_wording"] = "gifted Narrator Plan time" in by.get(uids["due_gift_days"][1], {}).get("html", "")
        out["paid_wording"] = "Your Narrator Plan ends" in by.get(uids["due_cancelled"][1], {}).get("html", "")
        out["store_link"] = "https://example.test/store" in by.get(uids["due_cancelled"][1], {}).get("html", "")
        out["subject"] = by.get(uids["due_cancelled"][1], {}).get("subject")
        n2 = await emails.send_plan_ending_reminders("https://example.test")
        out["second_run_sent"] = n2
        await db.entitlements.update_one({"user_id": uids["due_cancelled"][0]}, {"$set": {"expires_at": (now + timedelta(days=1)).isoformat()}})
        out["new_end_sent"] = await emails.send_plan_ending_reminders("https://example.test")
        # A failed send resets the mark so the next run retries.
        MINE.discard(uids["due_gift"][1])
        await db.entitlements.update_one({"user_id": uids["due_gift"][0]}, {"$set": {"expires_at": (now + timedelta(hours=11)).isoformat()}})
        await emails.send_plan_ending_reminders("https://example.test")
        out["failed_mark"] = (await db.entitlements.find_one({"user_id": uids["due_gift"][0]}))["ending_reminded_for"]
    finally:
        ids = [u for u, _ in uids.values()]
        await db.entitlements.delete_many({"user_id": {"$in": ids}})
        await db.users.delete_many({"user_id": {"$in": ids}})
    print("RESULT " + json.dumps(out))

asyncio.run(main())
