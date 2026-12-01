# Iteration 13: release-notes archive API, gift-reminder cron, Stripe charge.refunded webhook -> end_access.
import hashlib
import hmac
import json
import os
import subprocess
import sys
import time
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
import requests
from dotenv import dotenv_values
from pymongo import MongoClient

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL").rstrip("/")
ENV = dotenv_values(Path(__file__).resolve().parents[1] / ".env")
DB = MongoClient(ENV["MONGO_URL"])[ENV["DB_NAME"]]
CRON = ENV["WEBHOOK_CRON_SECRET"]
BUYER_EMAIL = "delivered@resend.dev"
ITEM = "sub-elevenlabs-narration"


def _login(email, pw):
    s = requests.Session()
    r = s.post(f"{BASE_URL}/api/auth/login", json={"email": email, "password": pw})
    if r.status_code != 200:
        pytest.skip(f"login failed {r.status_code}")
    tok = r.json().get("token") or r.json().get("access_token")
    if tok:
        s.headers["Authorization"] = f"Bearer {tok}"
    return s


# ---- release notes archive
class TestReleaseNotes:
    def test_requires_auth(self):
        assert requests.get(f"{BASE_URL}/api/ww/release-notes").status_code == 401

    def test_lists_356(self):
        s = _login(BUYER_EMAIL, "Passw0rd!")
        r = s.get(f"{BASE_URL}/api/ww/release-notes")
        assert r.status_code == 200
        data = r.json()
        assert isinstance(data, list) and data[0]["version"] == "3.5.6"
        assert "3.5.6" in data[0]["notes"] and len(data[0]["notes"]) > 50
        w = s.get(f"{BASE_URL}/api/ww/whats-new").json()
        assert w["version"] == "3.5.6" and w["notes"] == data[0]["notes"]


# ---- cron endpoint auth / idempotency
class TestCronAuth:
    url = f"{BASE_URL}/api/cron/gift-reminders"

    def test_missing_auth(self):
        assert requests.post(self.url, json={"run_id": "x"}).status_code == 401

    def test_wrong_auth(self):
        assert requests.post(self.url, json={"run_id": "x"}, headers={"Authorization": "Bearer nope"}).status_code == 401
        assert requests.post(self.url, json={"run_id": "x"}, headers={"Authorization": CRON}).status_code == 401

    def test_missing_run_id(self):
        r = requests.post(self.url, json={}, headers={"Authorization": f"Bearer {CRON}"})
        assert r.status_code == 400


def _due_codes():
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    import emails  # noqa
    return list(DB.gifts.find(emails.due_gifts_filter(datetime.now(timezone.utc)), {"_id": 0, "gift_code": 1, "buyer_id": 1}))


# ---- reminder logic end to end (emails only delivered@resend.dev)
class TestCronReminders:
    def test_reminder_schedule(self):
        buyer = DB.users.find_one({"email": BUYER_EMAIL}, {"_id": 0, "user_id": 1})
        assert buyer
        tag = uuid.uuid4().hex[:6]
        now = datetime.now(timezone.utc)
        rows = {  # code: (age_days, reminders_sent, status, expected_after)
            f"TEST_due0_{tag}": (8, 0, "unclaimed", 1),
            f"TEST_due1_{tag}": (15, 1, "unclaimed", 2),
            f"TEST_notdue1_{tag}": (10, 1, "unclaimed", 1),
            f"TEST_new_{tag}": (3, None, "unclaimed", None),
            f"TEST_claimed_{tag}": (30, 0, "claimed", 0),
            f"TEST_max_{tag}": (40, 3, "unclaimed", 3),
        }
        docs = []
        for code, (age, n, st, _) in rows.items():
            d = {"gift_code": code, "session_id": f"cs_{code}", "buyer_id": buyer["user_id"], "item_id": ITEM,
                 "title": "Narrator Plan", "months": 1, "recipient_name": "TEST_friend", "message": "", "status": st,
                 "created_at": (now - timedelta(days=age)).isoformat()}
            if n is not None:
                d["reminders_sent"] = n
            docs.append(d)
        DB.gifts.insert_many(docs)
        try:
            due = _due_codes()
            # Safety: never email anyone but the test buyer
            assert all(g["buyer_id"] == buyer["user_id"] for g in due), due
            assert {g["gift_code"] for g in due} >= {f"TEST_due0_{tag}", f"TEST_due1_{tag}"}
            run = f"TEST_run_{tag}"
            r = requests.post(f"{BASE_URL}/api/cron/gift-reminders", json={"run_id": run},
                              headers={"Authorization": f"Bearer {CRON}"})
            assert r.status_code == 200 and r.json() == {"accepted": True}
            time.sleep(10)
            for code, (_, _, _, exp) in rows.items():
                g = DB.gifts.find_one({"gift_code": code}, {"_id": 0})
                assert g.get("reminders_sent") == exp, (code, g.get("reminders_sent"), exp)
            # duplicate run id -> no new work
            r2 = requests.post(f"{BASE_URL}/api/cron/gift-reminders", json={"run_id": run},
                               headers={"Authorization": f"Bearer {CRON}"})
            assert r2.json() == {"accepted": True, "duplicate": True}
            r3 = requests.post(f"{BASE_URL}/api/cron/gift-reminders", json={},
                               headers={"Authorization": f"Bearer {CRON}", "X-Webhook-Id": run})
            assert r3.json().get("duplicate") is True
            time.sleep(3)
            assert DB.gifts.find_one({"gift_code": f"TEST_due0_{tag}"})["reminders_sent"] == 1
        finally:
            DB.gifts.delete_many({"gift_code": {"$in": list(rows)}})
            DB.cron_runs.delete_many({"run_id": f"TEST_run_{tag}"})


# ---- Stripe Dashboard refund webhook (self-signed with the configured secret, fake ids only)
def _secret():
    return os.environ.get("STRIPE_WEBHOOK_SECRET") or (DB.app_settings.find_one({"key": "stripe_webhook_secret"}) or {}).get("value")


def _send(event):
    payload = json.dumps(event)
    ts = int(time.time())
    sig = hmac.new(_secret().encode(), f"{ts}.{payload}".encode(), hashlib.sha256).hexdigest()
    return requests.post(f"{BASE_URL}/api/webhook/stripe", data=payload,
                         headers={"Stripe-Signature": f"t={ts},v1={sig}", "Content-Type": "application/json"})


class TestRefundWebhook:
    def test_bad_signature(self):
        r = requests.post(f"{BASE_URL}/api/webhook/stripe", data="{}", headers={"Stripe-Signature": "t=1,v1=bad"})
        assert r.status_code == 400

    def test_partial_dashboard_refund_revokes(self):
        if not _secret():
            pytest.skip("no webhook secret")
        tag = uuid.uuid4().hex[:8]
        uid, sid, pi = f"TEST_wh_{tag}", f"cs_TEST_wh_{tag}", f"pi_TEST_{tag}"
        DB.payment_transactions.insert_one({"session_id": sid, "user_id": uid, "item_id": ITEM, "title": "TEST_",
                                            "payment_status": "paid", "status": "completed", "amount": 10.0,
                                            "payment_intent_id": pi, "created_at": datetime.now(timezone.utc).isoformat()})
        DB.orders.insert_one({"order_id": sid, "user_id": uid, "item_id": ITEM, "status": "paid", "amount": 10.0})
        DB.entitlements.insert_one({"user_id": uid, "item_id": ITEM, "order_id": sid, "provider": "stripe",
                                    "expires_at": "2099-01-01T00:00:00+00:00", "revoked": False})
        try:
            ev = {"id": f"evt_TEST_{tag}", "object": "event", "type": "charge.refunded", "data": {"object": {
                "id": f"ch_TEST_{tag}", "object": "charge", "amount": 1000, "amount_refunded": 300, "refunded": False,
                "payment_intent": pi}}}
            r = _send(ev)
            assert r.status_code == 200, r.text
            t = DB.payment_transactions.find_one({"session_id": sid})
            assert t["payment_status"] == "partially_refunded" and t["refunded_amount"] == 3.0
            assert t["access_ended"] is True
            e = DB.entitlements.find_one({"user_id": uid})
            assert e["revoked"] is True and e["expires_at"] < "2099"
            assert DB.orders.find_one({"order_id": sid})["status"] == "partially_refunded"
            first_end = t["access_ended_at"]
            ev["data"]["object"].update(amount_refunded=1000, refunded=True)
            assert _send(ev).status_code == 200
            t = DB.payment_transactions.find_one({"session_id": sid})
            assert t["payment_status"] == "refunded" and t["access_ended_at"] == first_end
        finally:
            DB.payment_transactions.delete_many({"session_id": sid})
            DB.orders.delete_many({"order_id": sid})
            DB.entitlements.delete_many({"user_id": uid})


# ---- end_access direct scenarios (see end_access_scenarios.py)
class TestEndAccessDirect:
    def test_scenarios(self):
        out = subprocess.run([sys.executable, str(Path(__file__).with_name("end_access_scenarios.py"))],
                             capture_output=True, text=True, timeout=60)
        res = json.loads(out.stdout.strip().splitlines()[-1])
        assert res["A_own_purchase"]["first"] is True and res["A_own_purchase"]["second"] is False
        assert res["A_own_purchase"]["revoked"] is True
        b = res["B_banked_gift"]
        assert abs(b["gift_days"] - 10.0) < 1e-6 and b["gift_codes"] == ["other"] and b["revoked"] is False
        assert b["gift_status"] == "refunded"
        assert res["D_unclaimed_gift"]["gift_status"] == "refunded"
        assert res["E_gift_plan"]["revoked"] is True

    def test_other_purchase_not_revoked(self):
        """Entitlement from a different one-time purchase must not be revoked (None == None subscription match)."""
        out = subprocess.run([sys.executable, str(Path(__file__).with_name("end_access_scenarios.py"))],
                             capture_output=True, text=True, timeout=60)
        res = json.loads(out.stdout.strip().splitlines()[-1])
        assert res["C_other_purchase"]["revoked"] is False, "end_access revoked an entitlement from another purchase"
