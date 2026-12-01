# Iteration 15 UI fixtures: `setup` creates TEST data and prints ids; `cleanup <json>` removes exactly those.
import json
import os
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path

import requests
from dotenv import dotenv_values
from pymongo import MongoClient

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_worldward_engine import create_hyw  # noqa: E402

API = os.environ["REACT_APP_BACKEND_URL"].rstrip("/") + "/api"
ENV = dotenv_values(Path(__file__).resolve().parents[1] / ".env")
DB = MongoClient(ENV["MONGO_URL"])[ENV["DB_NAME"]]


def reg(prefix):
    email = f"delivered+{prefix}{uuid.uuid4().hex[:8]}@resend.dev"
    d = requests.post(f"{API}/auth/register", json={"email": email, "password": "Passw0rd!", "name": f"TEST_{prefix}"}, timeout=60).json()
    return {"Authorization": f"Bearer {d['token']}"}, d["user"]["user_id"], email


if sys.argv[1] == "setup":
    oh, ouid, oemail = reg("uiown")
    _, fuid, femail = reg("uifol")
    cid = create_hyw(oh)
    live = requests.post(f"{API}/ww/campaigns/{cid}/shares", headers=oh, json={"mode": "live"}, timeout=60).json()["share_id"]
    snap = requests.post(f"{API}/ww/campaigns/{cid}/shares", headers=oh, json={"mode": "snapshot"}, timeout=60).json()["share_id"]
    buyer = DB.users.find_one({"email": "delivered@resend.dev"}, {"_id": 0, "user_id": 1})
    code = f"TEST_ui{uuid.uuid4().hex[:8]}"
    DB.gifts.insert_one({"gift_code": code, "session_id": f"cs_{code}", "buyer_id": buyer["user_id"], "item_id": "sub-elevenlabs-narration",
                         "title": "Narrator Plan", "months": 1, "recipient_name": "Robin", "message": "Happy holidays, adventurer!",
                         "status": "unclaimed", "claimed_email_sent": False, "reminders_sent": 0,
                         "created_at": datetime.now(timezone.utc).isoformat()})
    print(json.dumps({"owner": oemail, "ouid": ouid, "follower": femail, "fuid": fuid, "cid": cid, "otok": oh["Authorization"][7:],
                      "live": live, "snap": snap, "gift": code}))
else:
    d = json.loads(sys.argv[2])
    oh = {"Authorization": f"Bearer {d['otok']}"}
    DB.gifts.delete_one({"gift_code": d["gift"]})
    for sid in (d["live"], d["snap"]):
        DB.story_follows.delete_many({"share_id": sid})
        DB.chapter_notices.delete_many({"share_id": sid})
        DB.shares.delete_one({"share_id": sid})
    requests.post(f"{API}/ww/campaigns/{d['cid']}/trash", headers=oh, timeout=60)
    requests.delete(f"{API}/ww/campaigns/{d['cid']}", headers=oh, timeout=60)
    for uid in (d["ouid"], d["fuid"]):
        DB.entitlements.delete_many({"user_id": uid})
        DB.users.delete_one({"user_id": uid})
        DB.user_sessions.delete_many({"user_id": uid})
    print("cleaned")
