# Iteration 14 helper: drives emails.send_refund_receipts in-process against throwaway rows owned by
# delivered@resend.dev and counts real sends (to @resend.dev test inboxes only). Prints a JSON result.
import asyncio
import json
import os
import sys
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import emails  # noqa: E402
from db import db, now_iso  # noqa: E402

BUYER = "delivered@resend.dev"
SENT = []
_real = emails.send_email


async def _counting(*, to, subject, html):
    assert to.endswith("@resend.dev"), f"refusing to email {to}"
    SENT.append({"to": to, "subject": subject, "html": html})
    if os.environ.get("T1_STUB"):
        emails._assert_safe_email(subject, html)  # guardrail still checked
        return "stub-id"  # logic-only mode: no real send (proxy rate limit)
    await asyncio.sleep(1.5)  # test pacing only: the email proxy rate-limits back-to-back sends (429)
    return await _real(to=to, subject=subject, html=html)

emails.send_email = _counting


async def main():
    buyer = await db.users.find_one({"email": BUYER}, {"_id": 0})
    friend_email = f"delivered+t1f{uuid.uuid4().hex[:6]}@resend.dev"
    friend_id = f"user_TEST_{uuid.uuid4().hex[:8]}"
    await db.users.insert_one({"user_id": friend_id, "email": friend_email, "name": "TEST_Friend", "created_at": now_iso()})
    sid = f"cs_TEST_{uuid.uuid4().hex[:10]}"
    sid2 = f"cs_TEST_{uuid.uuid4().hex[:10]}"
    out = {}
    try:
        # Gift purchase, claimed by friend, partially refunded $5 of $10.
        await db.payment_transactions.insert_one({"session_id": sid, "user_id": buyer["user_id"], "item_id": "sub-elevenlabs-narration",
                                                  "title": "TEST_Gift: Narrator Plan · 1 month", "amount": 10.0, "amount_total": 10.0, "gift": True,
                                                  "payment_status": "partially_refunded", "refunded_amount": 5.0, "created_at": now_iso()})
        await db.gifts.insert_one({"gift_code": f"TEST_{uuid.uuid4().hex[:8]}", "session_id": sid, "buyer_id": buyer["user_id"],
                                   "item_id": "sub-elevenlabs-narration", "title": "TEST_Narrator Plan", "months": 1, "status": "claimed",
                                   "claimed_by": friend_id, "created_at": now_iso()})
        await emails.send_refund_receipts(sid)
        t = await db.payment_transactions.find_one({"session_id": sid}, {"_id": 0})
        g = await db.gifts.find_one({"session_id": sid}, {"_id": 0})
        out["first"] = {"sent": [(s["to"], s["subject"]) for s in SENT], "receipt_sent_for": t.get("receipt_sent_for"),
                        "friend_note_sent": g.get("friend_note_sent"), "partial_text": "partial refund" in (SENT[0]["html"] if SENT else "")}
        n = len(SENT)
        await emails.send_refund_receipts(sid)  # same total -> nothing
        out["repeat_sends"] = len(SENT) - n
        n = len(SENT)
        await db.payment_transactions.update_one({"session_id": sid}, {"$set": {"refunded_amount": 10.0, "payment_status": "refunded"}})
        await emails.send_refund_receipts(sid)  # new total -> one receipt, no friend note
        t = await db.payment_transactions.find_one({"session_id": sid}, {"_id": 0})
        out["second_total"] = {"sent": [(s["to"], s["subject"]) for s in SENT[n:]], "receipt_sent_for": t.get("receipt_sent_for"),
                               "full_text_no_partial": "partial refund" not in (SENT[-1]["html"] if len(SENT) > n else "partial refund")}
        # Non-gift purchase: one receipt, no friend note; no refunded_amount -> nothing.
        n = len(SENT)
        await db.payment_transactions.insert_one({"session_id": sid2, "user_id": buyer["user_id"], "item_id": "sub-elevenlabs-narration",
                                                  "title": "TEST_Narrator Plan", "amount": 7.5, "gift": False, "payment_status": "paid",
                                                  "created_at": now_iso()})
        await emails.send_refund_receipts(sid2)
        out["no_refund_sends"] = len(SENT) - n
        await db.payment_transactions.update_one({"session_id": sid2}, {"$set": {"refunded_amount": 7.5, "payment_status": "refunded"}})
        await emails.send_refund_receipts(sid2)
        out["nongift"] = {"sent": [(s["to"], s["subject"]) for s in SENT[n:]]}
        await emails.send_refund_receipts("cs_TEST_does_not_exist")
        out["friend_email"] = friend_email
    finally:
        await db.payment_transactions.delete_many({"session_id": {"$in": [sid, sid2]}})
        await db.gifts.delete_many({"session_id": sid})
        await db.users.delete_one({"user_id": friend_id})
    print("RESULT " + json.dumps(out))

asyncio.run(main())
