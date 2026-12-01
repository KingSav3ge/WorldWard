# Direct checks of payments.end_access against throwaway Mongo rows (fake ids, no Stripe ids). Prints JSON results.
import asyncio
import json
import sys
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from db import db, now_iso  # noqa: E402
import payments  # noqa: E402
from billing_rules import gift_days  # noqa: E402

ITEM = "sub-elevenlabs-narration"


async def main():
    tag = uuid.uuid4().hex[:8]
    out, users, sessions, gifts = {}, [], [], []

    async def tx(sid, uid, **kw):
        sessions.append(sid)
        await db.payment_transactions.insert_one({"session_id": sid, "user_id": uid, "item_id": ITEM, "title": "TEST_",
                                                  "payment_status": "refunded", "status": "refunded", "created_at": now_iso(), **kw})

    async def ent(uid, **kw):
        users.append(uid)
        await db.entitlements.insert_one({"user_id": uid, "item_id": ITEM, "kind": "subscription", "title": "TEST_",
                                          "provider": "stripe", "expires_at": "2099-01-01T00:00:00+00:00",
                                          "revoked": False, "cancelled": False, **kw})

    async def get_ent(uid):
        return await db.entitlements.find_one({"user_id": uid, "item_id": ITEM}, {"_id": 0})

    try:
        # A: own purchase -> revoked; second call False
        ua, sa = f"TEST_ua_{tag}", f"cs_TEST_a_{tag}"
        await tx(sa, ua)
        await ent(ua, order_id=sa)
        r1 = await payments.end_access(sa)
        e = await get_ent(ua)
        r2 = await payments.end_access(sa)
        out["A_own_purchase"] = {"first": r1, "second": r2, "revoked": e.get("revoked"), "expires_at": e.get("expires_at")}

        # B: banked gift -> only its days removed
        ub, sb, code = f"TEST_ub_{tag}", f"cs_TEST_b_{tag}", f"TESTgift{tag}"
        await tx(sb, f"TEST_buyer_{tag}", gift=True)
        gifts.append(code)
        await db.gifts.insert_one({"gift_code": code, "session_id": sb, "buyer_id": f"TEST_buyer_{tag}", "item_id": ITEM,
                                   "title": "TEST_", "months": 1, "status": "claimed", "claimed_by": ub, "created_at": now_iso()})
        await ent(ub, order_id=f"cs_TEST_own_{tag}", subscription_id=f"sub_TEST_{tag}", gift_days=gift_days(1) + 10,
                  gift_codes=[code, "other"])
        r1 = await payments.end_access(sb)
        e = await get_ent(ub)
        g = await db.gifts.find_one({"gift_code": code}, {"_id": 0})
        out["B_banked_gift"] = {"first": r1, "gift_days": e.get("gift_days"), "expected_days": 10.0,
                                "gift_codes": e.get("gift_codes"), "revoked": e.get("revoked"),
                                "expires_at": e.get("expires_at"), "gift_status": g.get("status")}

        # C: entitlement from a different one-time purchase (no subscription ids) -> must stay
        uc, sc = f"TEST_uc_{tag}", f"cs_TEST_c_{tag}"
        await tx(sc, uc)
        await ent(uc, order_id=f"cs_TEST_other_{tag}")
        r1 = await payments.end_access(sc)
        e = await get_ent(uc)
        out["C_other_purchase"] = {"first": r1, "revoked": e.get("revoked"), "expires_at": e.get("expires_at")}

        # D: unclaimed gift -> gift refunded, nobody's entitlement touched
        sd, coded = f"cs_TEST_d_{tag}", f"TESTgiftd{tag}"
        await tx(sd, f"TEST_buyer_{tag}", gift=True)
        gifts.append(coded)
        await db.gifts.insert_one({"gift_code": coded, "session_id": sd, "buyer_id": f"TEST_buyer_{tag}", "item_id": ITEM,
                                   "title": "TEST_", "months": 1, "status": "unclaimed", "created_at": now_iso()})
        r1 = await payments.end_access(sd)
        g = await db.gifts.find_one({"gift_code": coded}, {"_id": 0})
        out["D_unclaimed_gift"] = {"first": r1, "gift_status": g.get("status")}

        # E: claimed (not banked) gift-only plan -> revoked
        ue, se, codee = f"TEST_ue_{tag}", f"cs_TEST_e_{tag}", f"TESTgifte{tag}"
        await tx(se, f"TEST_buyer_{tag}", gift=True)
        gifts.append(codee)
        await db.gifts.insert_one({"gift_code": codee, "session_id": se, "buyer_id": f"TEST_buyer_{tag}", "item_id": ITEM,
                                   "title": "TEST_", "months": 1, "status": "claimed", "claimed_by": ue, "created_at": now_iso()})
        await ent(ue, order_id=codee, provider="gift")
        r1 = await payments.end_access(se)
        e = await get_ent(ue)
        out["E_gift_plan"] = {"first": r1, "revoked": e.get("revoked")}
    finally:
        await db.payment_transactions.delete_many({"session_id": {"$in": sessions}})
        await db.entitlements.delete_many({"user_id": {"$in": users}})
        await db.gifts.delete_many({"gift_code": {"$in": gifts}})
    print(json.dumps(out))


asyncio.run(main())
