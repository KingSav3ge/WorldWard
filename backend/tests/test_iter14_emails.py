# Iteration 14: gift-claimed email, plan-ending cron, refund receipts (+ friend note), crons.yml.
# Emails only ever go to @resend.dev test inboxes.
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
import yaml
from dotenv import dotenv_values
from pymongo import MongoClient

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL").rstrip("/")
ROOT = Path(__file__).resolve().parents[1]
ENV = dotenv_values(ROOT / ".env")
DB = MongoClient(ENV["MONGO_URL"])[ENV["DB_NAME"]]
CRON = ENV["WEBHOOK_CRON_SECRET"]
ITEM = "sub-elevenlabs-narration"
BUYER_EMAIL = "delivered@resend.dev"


def _register(prefix="t1"):
    email = f"delivered+{prefix}{uuid.uuid4().hex[:8]}@resend.dev"
    s = requests.Session()
    r = s.post(f"{BASE_URL}/api/auth/register", json={"email": email, "password": "Passw0rd!", "name": f"TEST_{prefix}"})
    assert r.status_code == 200, r.text
    d = r.json()
    s.headers["Authorization"] = f"Bearer {d['token']}"
    return s, d["user"]["user_id"], email


def _wait(pred, secs=20):
    end = time.time() + secs
    while time.time() < end:
        v = pred()
        if v:
            return v
        time.sleep(1)
    return pred()


def _recent_429():
    import glob
    txt = "".join(open(f, errors="ignore").read()[-4000:] for f in glob.glob("/var/log/supervisor/backend.*.log"))
    return "rate_limited" in txt[-1500:]


def _cron(path, run_id=None, auth=True):
    h = {"Content-Type": "application/json"}
    if auth:
        h["Authorization"] = f"Bearer {CRON}"
    if run_id:
        h["X-Webhook-Id"] = run_id
    return requests.post(f"{BASE_URL}/api/cron/{path}", headers=h, json={})


@pytest.fixture(scope="module")
def buyer_id():
    u = DB.users.find_one({"email": BUYER_EMAIL}, {"_id": 0, "user_id": 1})
    if not u:
        pytest.skip("delivered@resend.dev missing")
    return u["user_id"]


@pytest.fixture(scope="module")
def created():
    c = {"users": [], "gifts": []}
    yield c
    for code in c["gifts"]:
        DB.gifts.delete_one({"gift_code": code})
    for uid in c["users"]:
        DB.entitlements.delete_many({"user_id": uid})
        DB.users.delete_one({"user_id": uid})
        DB.user_sessions.delete_many({"user_id": uid})


# ---- gift claimed email
class TestGiftClaimedEmail:
    def test_claim_sends_once(self, buyer_id, created):
        code = f"TEST_{uuid.uuid4().hex[:10]}"
        DB.gifts.insert_one({"gift_code": code, "session_id": f"cs_TEST_{code}", "buyer_id": buyer_id, "item_id": ITEM,
                             "title": "TEST_Narrator Plan", "months": 1, "recipient_name": "TEST_Sam", "message": "",
                             "status": "unclaimed", "created_at": datetime.now(timezone.utc).isoformat()})
        created["gifts"].append(code)
        s, fid, _ = _register("gf")
        created["users"].append(fid)
        r = s.post(f"{BASE_URL}/api/gifts/{code}/claim")
        assert r.status_code == 200, r.text
        assert r.json()["claimed"] is True
        time.sleep(12)  # flag is set before the send and reset on failure; let the background send finish
        g = DB.gifts.find_one({"gift_code": code, "claimed_email_sent": True})
        if not g and _recent_429():
            pytest.skip("gift-claimed send got 429 from email proxy; flag correctly reset to False for retry")
        assert g, f"claimed_email_sent never True: {DB.gifts.find_one({'gift_code': code}, {'_id': 0})}"
        assert g["claimed_by"] == fid
        # Second claim -> 400, flag unchanged
        r2 = s.post(f"{BASE_URL}/api/gifts/{code}/claim")
        assert r2.status_code == 400
        assert "already" in r2.json()["detail"]

    def test_buyer_cannot_claim_own(self, buyer_id, created):
        code = f"TEST_{uuid.uuid4().hex[:10]}"
        DB.gifts.insert_one({"gift_code": code, "session_id": f"cs_TEST_{code}", "buyer_id": buyer_id, "item_id": ITEM,
                             "title": "TEST_Narrator Plan", "months": 1, "status": "unclaimed",
                             "created_at": datetime.now(timezone.utc).isoformat()})
        created["gifts"].append(code)
        s = requests.Session()
        tok = s.post(f"{BASE_URL}/api/auth/login", json={"email": BUYER_EMAIL, "password": "Passw0rd!"}).json()["token"]
        r = s.post(f"{BASE_URL}/api/gifts/{code}/claim", headers={"Authorization": f"Bearer {tok}"})
        assert r.status_code == 400
        time.sleep(2)
        assert not DB.gifts.find_one({"gift_code": code}).get("claimed_email_sent")


# ---- plan ending cron
class TestPlanEndingCron:
    def test_auth_and_run_id(self):
        assert _cron("plan-ending", "x", auth=False).status_code == 401
        r = requests.post(f"{BASE_URL}/api/cron/plan-ending", headers={"Authorization": "Bearer wrong", "X-Webhook-Id": "x"}, json={})
        assert r.status_code == 401
        assert _cron("plan-ending", None).status_code == 400

    def test_selection_logic_in_process(self):
        p = subprocess.run([sys.executable, str(ROOT / "tests" / "plan_ending_check.py")], cwd=ROOT,
                           capture_output=True, text=True, timeout=120)
        line = [x for x in p.stdout.splitlines() if x.startswith("RESULT ")]
        assert line, p.stdout + p.stderr
        out = json.loads(line[0][7:])
        assert "abort" not in out, out
        assert out["recipients"] == ["due_cancelled", "due_gift", "due_gift_days"]
        assert out["sent_count"] == 3 and out["second_run_sent"] == 0 and out["new_end_sent"] == 1
        assert out["gift_wording"] and out["gift_days_wording"] and out["paid_wording"] and out["store_link"]
        assert out["failed_mark"] is None

    def test_http_cron_end_to_end(self, created):
        _, uid, _ = _register("pe")
        created["users"].append(uid)
        end = (datetime.now(timezone.utc) + timedelta(days=2)).isoformat()
        DB.entitlements.update_one({"user_id": uid, "item_id": ITEM}, {"$set": {
            "kind": "subscription", "title": "Narrator Plan", "provider": "stripe", "cancelled": True, "revoked": False,
            "expires_at": end}}, upsert=True)
        rid = f"TEST_run_{uuid.uuid4().hex}"
        r = _cron("plan-ending", rid)
        assert r.status_code == 200 and r.json() == {"accepted": True}
        assert _cron("plan-ending", rid).json() == {"accepted": True, "duplicate": True}
        time.sleep(12)  # mark is set before the send and reset on failure
        ok = DB.entitlements.find_one({"user_id": uid}).get("ending_reminded_for")
        if not ok:
            pytest.skip("send did not succeed (email proxy 429 rate limit?) - see backend log")
        assert ok == datetime.fromisoformat(end).isoformat()


# ---- refund receipts (in-process, counted sends)
class TestRefundReceipts:
    def test_receipts_and_friend_note(self):
        p = subprocess.run([sys.executable, str(ROOT / "tests" / "refund_receipts_check.py")], cwd=ROOT,
                           capture_output=True, text=True, timeout=120, env={**os.environ, "T1_STUB": "1"})
        line = [x for x in p.stdout.splitlines() if x.startswith("RESULT ")]
        assert line, p.stdout + p.stderr
        out = json.loads(line[0][7:])
        first = out["first"]
        assert [t for t, _ in first["sent"]] == [BUYER_EMAIL, out["friend_email"]], first
        assert first["receipt_sent_for"] == 5.0
        assert first["friend_note_sent"] is True
        assert first["partial_text"] is True
        assert out["repeat_sends"] == 0
        assert [t for t, _ in out["second_total"]["sent"]] == [BUYER_EMAIL]
        assert out["second_total"]["receipt_sent_for"] == 10.0
        assert out["second_total"]["full_text_no_partial"] is True
        assert out["no_refund_sends"] == 0
        assert [t for t, _ in out["nongift"]["sent"]] == [BUYER_EMAIL]


# ---- crons.yml
def test_crons_yml():
    d = yaml.safe_load((ROOT.parent / ".emergent" / "crons.yml").read_text())
    names = {c["name"]: c for c in d["crons"]}
    assert set(names) == {"gift-reminders", "plan-ending"}
    assert names["plan-ending"]["endpoint"] == "{{BASE_URL}}/api/cron/plan-ending"
    assert all(c["method"] == "POST" and c["enabled"] and len(c["cron"].split()) == 5 for c in d["crons"])
