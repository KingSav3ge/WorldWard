# Iteration 15: email preferences, public gift preview, follow a live storybook, new-chapter email.
# Emails only ever go to @resend.dev test inboxes.
import json
import os
import subprocess
import sys
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
import requests
from dotenv import dotenv_values
from pymongo import MongoClient

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_worldward_engine import create_hyw  # noqa: E402

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL").rstrip("/")
API = f"{BASE_URL}/api"
ROOT = Path(__file__).resolve().parents[1]
ENV = dotenv_values(ROOT / ".env")
DB = MongoClient(ENV["MONGO_URL"])[ENV["DB_NAME"]]
ITEM = "sub-elevenlabs-narration"
BUYER_EMAIL = "delivered@resend.dev"


def _register(prefix):
    email = f"delivered+{prefix}{uuid.uuid4().hex[:8]}@resend.dev"
    r = requests.post(f"{API}/auth/register", json={"email": email, "password": "Passw0rd!", "name": f"TEST_{prefix}"}, timeout=60)
    assert r.status_code == 200, r.text
    d = r.json()
    return {"Authorization": f"Bearer {d['token']}"}, d["user"]["user_id"], email


def _helper(mode, args):
    p = subprocess.run([sys.executable, str(ROOT / "tests" / "iter15_email_check.py"), mode, json.dumps(args)], cwd=ROOT,
                       capture_output=True, text=True, timeout=180)
    line = [x for x in p.stdout.splitlines() if x.startswith("RESULT ")]
    assert line, p.stdout + p.stderr
    return json.loads(line[0][7:])


@pytest.fixture(scope="module")
def created():
    c = {"users": [], "gifts": [], "campaigns": [], "shares": []}
    yield c
    for code in c["gifts"]:
        DB.gifts.delete_one({"gift_code": code})
    for sid in c["shares"]:
        DB.story_follows.delete_many({"share_id": sid})
        DB.chapter_notices.delete_many({"share_id": sid})
        DB.shares.delete_one({"share_id": sid})
    for cid, h in c["campaigns"]:
        requests.post(f"{API}/ww/campaigns/{cid}/trash", headers=h, timeout=60)
        requests.delete(f"{API}/ww/campaigns/{cid}", headers=h, timeout=60)
    for uid in c["users"]:
        DB.entitlements.delete_many({"user_id": uid})
        DB.users.delete_one({"user_id": uid})
        DB.user_sessions.delete_many({"user_id": uid})


# ---- email preferences API
class TestEmailPrefs:
    def test_defaults_toggle_persist_and_validation(self, created):
        h, uid, _ = _register("ep")
        created["users"].append(uid)
        assert requests.get(f"{API}/account/email-prefs", timeout=30).status_code == 401
        r = requests.get(f"{API}/account/email-prefs", headers=h, timeout=30)
        assert r.status_code == 200 and r.json() == {"gift_reminders": True, "plan_ending": True, "new_chapters": True}
        r = requests.put(f"{API}/account/email-prefs", headers=h, json={"new_chapters": False, "bogus": False}, timeout=30)
        assert r.status_code == 200 and r.json() == {"gift_reminders": True, "plan_ending": True, "new_chapters": False}
        assert requests.get(f"{API}/account/email-prefs", headers=h, timeout=30).json()["new_chapters"] is False
        for bad in ({}, {"bogus": True}, {"gift_reminders": "no"}, {"plan_ending": 0}):
            assert requests.put(f"{API}/account/email-prefs", headers=h, json=bad, timeout=30).status_code == 400, bad
        assert requests.put(f"{API}/account/email-prefs", json={"plan_ending": False}, timeout=30).status_code == 401

    def test_gift_reminder_opt_out(self, created):
        h, uid, _ = _register("gr")
        created["users"].append(uid)
        requests.put(f"{API}/account/email-prefs", headers=h, json={"gift_reminders": False}, timeout=30)
        code = f"TEST_gr{uuid.uuid4().hex[:8]}"
        created["gifts"].append(code)
        DB.gifts.insert_one({"gift_code": code, "session_id": f"cs_{code}", "buyer_id": uid, "item_id": ITEM, "title": "Narrator Plan",
                             "months": 1, "recipient_name": "Sam", "message": "", "status": "unclaimed",
                             "created_at": (datetime.now(timezone.utc) - timedelta(days=8)).isoformat()})
        out = _helper("gift_reminders", {"codes": [code]})
        assert out["count"] == 0 and out["to"] == []
        assert int(DB.gifts.find_one({"gift_code": code}).get("reminders_sent") or 0) == 0  # slot released
        # turn back on -> one reminder (counted, not sent)
        requests.put(f"{API}/account/email-prefs", headers=h, json={"gift_reminders": True}, timeout=30)
        out = _helper("gift_reminders", {"codes": [code]})
        assert out["count"] == 1 and len(out["to"]) == 1

    def test_plan_ending_opt_out(self, created):
        h, uid, _ = _register("pe")
        created["users"].append(uid)
        requests.put(f"{API}/account/email-prefs", headers=h, json={"plan_ending": False}, timeout=30)
        DB.entitlements.update_one({"user_id": uid, "item_id": ITEM}, {"$set": {
            "kind": "subscription", "title": "Narrator Plan", "provider": "stripe", "cancelled": True, "revoked": False,
            "expires_at": (datetime.now(timezone.utc) + timedelta(days=2)).isoformat()}}, upsert=True)
        out = _helper("plan_ending", {"uid": uid})
        assert out["count"] == 0 and out["to"] == []


# ---- public gift preview
class TestGiftPublic:
    def test_preview_fields_and_privacy(self, created):
        buyer = DB.users.find_one({"email": BUYER_EMAIL}, {"_id": 0, "user_id": 1, "name": 1})
        if not buyer:
            pytest.skip("buyer missing")
        r = requests.get(f"{API}/public/gifts/remindtest1", timeout=30)
        assert r.status_code == 200, r.text
        d = r.json()
        assert d["status"] == "unclaimed" and d["title"] == "Narrator Plan" and d["months"] == 2
        assert d["recipient_name"] == "Sam" and d["from"] == buyer["name"]
        assert d.get("image") and d.get("description")
        txt = r.text
        assert "@" not in txt and buyer["user_id"] not in txt and "buyer_id" not in txt and "claimed_by" not in txt
        assert requests.get(f"{API}/public/gifts/nope_{uuid.uuid4().hex[:6]}", timeout=30).status_code == 404

    def test_claimed_gift_status(self, created):
        buyer = DB.users.find_one({"email": BUYER_EMAIL}, {"_id": 0, "user_id": 1})
        code = f"TEST_cl{uuid.uuid4().hex[:8]}"
        created["gifts"].append(code)
        DB.gifts.insert_one({"gift_code": code, "session_id": f"cs_{code}", "buyer_id": buyer["user_id"], "item_id": ITEM,
                             "title": "Narrator Plan", "months": 1, "recipient_name": "", "message": "Enjoy!", "status": "claimed",
                             "claimed_by": "user_x", "claimed_email_sent": True, "created_at": datetime.now(timezone.utc).isoformat()})
        d = requests.get(f"{API}/public/gifts/{code}", timeout=30).json()
        assert d["status"] == "claimed" and d["message"] == "Enjoy!" and "user_x" not in json.dumps(d)


# ---- follow a live storybook + new chapter email
@pytest.fixture(scope="module")
def story(created):
    oh, ouid, _ = _register("own")
    created["users"].append(ouid)
    cid = create_hyw(oh)
    created["campaigns"].append((cid, oh))
    live = requests.post(f"{API}/ww/campaigns/{cid}/shares", headers=oh, json={"mode": "live"}, timeout=60).json()["share_id"]
    snap = requests.post(f"{API}/ww/campaigns/{cid}/shares", headers=oh, json={"mode": "snapshot"}, timeout=60).json()["share_id"]
    created["shares"] += [live, snap]
    return {"oh": oh, "ouid": ouid, "cid": cid, "live": live, "snap": snap}


class TestFollow:
    def test_follow_rules(self, story, created):
        fh, fuid, _ = _register("fa")
        created["users"].append(fuid)
        live, snap, oh = story["live"], story["snap"], story["oh"]
        assert requests.get(f"{API}/ww/stories/{live}/follow", timeout=30).status_code == 401
        assert requests.get(f"{API}/ww/stories/{live}/follow", headers=fh, timeout=30).json() == {"following": False, "can_follow": True}
        assert requests.get(f"{API}/ww/stories/{live}/follow", headers=oh, timeout=30).json()["can_follow"] is False
        assert requests.get(f"{API}/ww/stories/{snap}/follow", headers=fh, timeout=30).json()["can_follow"] is False
        r = requests.post(f"{API}/ww/stories/{live}/follow", headers=fh, timeout=30)
        assert r.status_code == 200 and r.json() == {"following": True, "can_follow": True}
        assert requests.post(f"{API}/ww/stories/{live}/follow", headers=fh, timeout=30).status_code == 200  # idempotent
        assert DB.story_follows.count_documents({"share_id": live, "user_id": fuid}) == 1
        assert requests.get(f"{API}/ww/stories/{live}/follow", headers=fh, timeout=30).json()["following"] is True
        assert requests.post(f"{API}/ww/stories/{snap}/follow", headers=fh, timeout=30).status_code == 400
        assert requests.post(f"{API}/ww/stories/{live}/follow", headers=oh, timeout=30).status_code == 400
        assert requests.post(f"{API}/ww/stories/nope{uuid.uuid4().hex[:6]}/follow", headers=fh, timeout=30).status_code == 404
        r = requests.delete(f"{API}/ww/stories/{live}/follow", headers=fh, timeout=30)
        assert r.status_code == 200 and r.json()["following"] is False
        assert DB.story_follows.count_documents({"share_id": live, "user_id": fuid}) == 0

    def test_inactive_share_404(self, story, created):
        fh, fuid, _ = _register("fi")
        created["users"].append(fuid)
        sid = requests.post(f"{API}/ww/campaigns/{story['cid']}/shares", headers=story["oh"], json={"mode": "live"}, timeout=60).json()["share_id"]
        created["shares"].append(sid)
        DB.shares.update_one({"share_id": sid}, {"$set": {"active": False}})
        assert requests.post(f"{API}/ww/stories/{sid}/follow", headers=fh, timeout=30).status_code == 404

    def test_new_chapter_email_once(self, story, created):
        live = story["live"]
        on_h, on_uid, on_email = _register("chon")
        off_h, off_uid, _ = _register("choff")
        created["users"] += [on_uid, off_uid]
        for h in (on_h, off_h):
            assert requests.post(f"{API}/ww/stories/{live}/follow", headers=h, timeout=30).status_code == 200
        requests.put(f"{API}/account/email-prefs", headers=off_h, json={"new_chapters": False}, timeout=30)
        # owner sneaks into followers directly -> must be skipped
        DB.story_follows.insert_one({"share_id": live, "user_id": story["ouid"], "origin": BASE_URL, "created_at": "x"})
        out = _helper("chapter", {"cid": story["cid"], "chapter": 2, "share_id": live})
        assert out["first"] == [on_email], out
        assert out["first_html_ok"]
        assert out["second"] == []
        n = DB.chapter_notices.find_one({"share_id": live, "user_id": on_uid, "chapter": 2})
        if not n["sent"]:
            pytest.skip("email proxy send failed (429?) - sent flag reset; see backend log")
        assert DB.chapter_notices.count_documents({"share_id": live, "user_id": off_uid}) == 0
