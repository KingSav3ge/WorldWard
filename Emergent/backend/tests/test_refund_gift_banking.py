# Refund/gift fixes (iteration 11): charge.refunded partial status, reconcile_partial_refunds,
# gift banking for a friend with a running Stripe Narrator Plan, Billing '· gift' label data.
import os
import sys
import uuid
import asyncio
from datetime import datetime, timedelta, timezone

import pytest
import requests
from dotenv import load_dotenv
from pymongo import MongoClient

sys.path.insert(0, "/app/backend")
load_dotenv("/app/backend/.env")

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL").rstrip("/")
API = f"{BASE_URL}/api"
T = 60
ADMIN_ID = "user_3c7d04b16d58"
PLAN = "sub-elevenlabs-narration"
mdb = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]


def login(email, pw):
    r = requests.post(f"{API}/auth/login", json={"email": email, "password": pw}, timeout=T)
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['token']}"}


def parse(s):
    return datetime.fromisoformat(s.replace("Z", "+00:00"))


# ---- billing_rules.charge_refund_status
def test_charge_refund_status_partial():
    from billing_rules import charge_refund_status
    assert charge_refund_status(299, 239, False) == ("partially_refunded", 2.39)
    assert charge_refund_status(299, 299, False)[0] == "refunded"
    assert charge_refund_status(299, 100, True)[0] == "refunded"


# ---- payments.reconcile_partial_refunds
def test_reconcile_partial_refunds():
    sid = f"cs_TEST_{uuid.uuid4().hex[:10]}"
    sid_full = f"cs_TEST_{uuid.uuid4().hex[:10]}"
    base = {"user_id": ADMIN_ID, "title": "TEST_reconcile", "created_at": "2026-11-20T10:00:00+00:00"}
    mdb.payment_transactions.insert_one({**base, "session_id": sid, "payment_status": "refunded", "amount_total": 2.99, "refunded_amount": 1.5})
    mdb.payment_transactions.insert_one({**base, "session_id": sid_full, "payment_status": "refunded", "amount_total": 2.99, "refunded_amount": 2.99})
    try:
        import payments

        async def run():
            # Rebind the motor client to this loop
            from motor.motor_asyncio import AsyncIOMotorClient
            payments.db = AsyncIOMotorClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
            return await payments.reconcile_partial_refunds()
        fixed = asyncio.run(run())
        assert fixed >= 1
        assert mdb.payment_transactions.find_one({"session_id": sid})["payment_status"] == "partially_refunded"
        assert mdb.payment_transactions.find_one({"session_id": sid_full})["payment_status"] == "refunded"
    finally:
        mdb.payment_transactions.delete_many({"session_id": {"$in": [sid, sid_full]}})


# ---- gift banking for a friend who already pays
def test_gift_banked_after_paid_plan():
    email = f"test_bank_{uuid.uuid4().hex[:8]}@example.com"
    r = requests.post(f"{API}/auth/register", json={"email": email, "password": "Passw0rd!", "name": "TEST_bank"}, timeout=T)
    assert r.status_code in (200, 201), r.text
    h = login(email, "Passw0rd!")
    uid = requests.get(f"{API}/auth/me", headers=h, timeout=T).json()["user_id"]
    exp = datetime.now(timezone.utc) + timedelta(days=20)
    code = f"testbank{uuid.uuid4().hex[:8]}"
    mdb.entitlements.insert_one({"user_id": uid, "item_id": PLAN, "kind": "subscription", "title": "Narrator Plan",
                                 "provider": "stripe", "subscription_id": "sub_test", "expires_at": exp.isoformat(),
                                 "cancelled": False, "revoked": False, "granted_at": datetime.now(timezone.utc).isoformat()})
    mdb.gifts.insert_one({"gift_code": code, "session_id": f"cs_TEST_{code}", "buyer_id": ADMIN_ID, "item_id": PLAN,
                          "title": "Narrator Plan", "months": 2, "status": "unclaimed", "created_at": "2026-11-29T00:00:00+00:00"})
    try:
        c = requests.post(f"{API}/gifts/{code}/claim", headers=h, timeout=T)
        assert c.status_code == 200, c.text
        d = c.json()
        assert d["banked"] is True and abs(d["gift_days"] - 365 / 6) < 1e-6, d
        ents = requests.get(f"{API}/store/entitlements", headers=h, timeout=T).json()
        ents = ents.get("entitlements", ents) if isinstance(ents, dict) else ents
        e = [x for x in ents if x["item_id"] == PLAN][0]
        assert e["provider"] == "stripe" and e["subscription_id"] == "sub_test"
        delta = parse(e["effective_expires_at"]) - exp
        assert abs(delta.total_seconds() - 365 / 6 * 86400) < 120, delta
        assert parse(e["expires_at"]) - exp < timedelta(seconds=5)  # paid period untouched
        # Second claim refused
        again = requests.post(f"{API}/gifts/{code}/claim", headers=h, timeout=T)
        assert again.status_code == 400
    finally:
        mdb.entitlements.delete_many({"user_id": uid})
        mdb.gifts.delete_one({"gift_code": code})
        mdb.users.delete_one({"user_id": uid})
        mdb.user_sessions.delete_many({"user_id": uid})


# ---- gift.friend's plan is a gift (Billing label data)
def test_friend_plan_is_gift():
    h = login("gift.friend@example.com", "Friend12345!")
    ents = requests.get(f"{API}/store/entitlements", headers=h, timeout=T).json()
    ents = ents.get("entitlements", ents) if isinstance(ents, dict) else ents
    e = [x for x in ents if x["item_id"] == PLAN][0]
    assert e["provider"] == "gift" and e["active"] is True
