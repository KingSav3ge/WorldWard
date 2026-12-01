# Iteration 10: gifts (prices/checkout/claim), heartbeat, admin refunds, creator statements, storybook cover video.
import os
import sys
from datetime import datetime, timezone

import pytest
import requests
from pymongo import MongoClient

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from test_worldward_engine import API, T, login, hdr, admin_login  # noqa: E402

ORIGIN = os.environ.get("REACT_APP_BACKEND_URL").rstrip("/")
ADMIN_ID = "user_3c7d04b16d58"
CID = "0b16248c1701f5d3a740b4ab40af936d"


def _db():
    from dotenv import dotenv_values
    env = dotenv_values("/app/backend/.env")
    return MongoClient(env["MONGO_URL"])[env["DB_NAME"]]


@pytest.fixture(scope="module")
def admin():
    return hdr(login(*admin_login()))


@pytest.fixture(scope="module")
def friend():
    return hdr(login("gift.friend@example.com", "Friend12345!"))


# ---- refund formula
def test_refund_formula():
    import commerce
    got = [commerce.refund_amount(10, h) for h in (0, 0.9, 1, 2, 4.5, 5, 7)]
    assert got == [10, 10, 8, 6, 2, 0, 0]


# ---- gifts
def test_gift_prices():
    r = requests.get(f"{API}/gifts/prices", timeout=T)
    assert r.status_code == 200
    m = {x["months"]: (x["price"], x["discount"]) for x in r.json()["months"]}
    assert m == {1: (5.99, 0), 2: (11.98, 0), 4: (23.96, 0), 6: (32.35, 10), 9: (48.52, 10), 12: (57.5, 20)}


def test_gift_checkout_bad_months(admin):
    r = requests.post(f"{API}/payments/checkout", headers=admin, timeout=T,
                      json={"item_id": "sub-elevenlabs-narration", "origin_url": ORIGIN, "gift": True, "months": 7})
    assert r.status_code == 400


def test_gift_checkout_ok_and_not_listed_as_paid(admin):
    r = requests.post(f"{API}/payments/checkout", headers=admin, timeout=T,
                      json={"item_id": "sub-elevenlabs-narration", "origin_url": ORIGIN, "gift": True, "months": 12,
                            "recipient_name": "TEST_Sam", "message": "TEST"})
    assert r.status_code == 200, r.text
    d = r.json()
    assert "checkout.stripe.com" in d["checkout_url"]
    tx = _db().payment_transactions.find_one({"session_id": d["session_id"]})
    assert tx["amount"] == 57.5 and tx["months"] == 12 and tx["gift"] is True
    rows = requests.get(f"{API}/admin/payments", headers=admin, timeout=T).json()
    assert d["session_id"] not in [x["session_id"] for x in rows]
    _db().payment_transactions.delete_one({"session_id": d["session_id"]})


def test_gift_preview_claimed_and_invalid(admin, friend):
    r = requests.get(f"{API}/gifts/testgift123", headers=friend, timeout=T)
    assert r.status_code == 200 and r.json()["status"] == "claimed" and r.json()["own"] is False
    r = requests.get(f"{API}/gifts/testgift123", headers=admin, timeout=T)
    assert r.json()["own"] is True
    assert requests.get(f"{API}/gifts/doesnotexist", headers=friend, timeout=T).status_code == 404
    r = requests.post(f"{API}/gifts/testgift123/claim", headers=friend, timeout=T)
    assert r.status_code == 400


def test_gifts_mine(admin):
    r = requests.get(f"{API}/gifts/mine", headers=admin, timeout=T)
    assert r.status_code == 200
    g = [x for x in r.json() if x["gift_code"] == "testgift123"]
    assert g and g[0]["status"] == "claimed" and "claimed_by" not in g[0] and "session_id" not in g[0]


# ---- admin refunds
def test_admin_payments_row(admin):
    rows = requests.get(f"{API}/admin/payments", headers=admin, timeout=T).json()
    row = [x for x in rows if x["session_id"] == "cs_test_refundcheck"]
    assert all(x["status"] in ("paid", "refunded", "partially_refunded") for x in rows)
    # 2.39 of 2.99 stays partially_refunded; a follow-up refund of the 0.60 left makes it refunded.
    expected = "partially_refunded" if row[0]["refunded_amount"] < 2.99 else "refunded"
    assert row and row[0]["status"] == expected and row[0]["refunded_amount"] in (2.39, 2.99), row[0]


def test_refund_again_400(admin):
    # cs_test_refundcheck is now fully refunded (test mode), so nothing is left to refund.
    r = requests.post(f"{API}/admin/payments/cs_test_refundcheck/refund", headers=admin, timeout=T)
    assert r.status_code == 400


def test_admin_payments_non_admin_403(friend):
    assert requests.get(f"{API}/admin/payments", headers=friend, timeout=T).status_code == 403
    assert requests.post(f"{API}/admin/payments/cs_test_refundcheck/refund", headers=friend, timeout=T).status_code == 403


# ---- heartbeat
def test_heartbeat_idempotent(friend):
    uid = _db().users.find_one({"email": "gift.friend@example.com"})["user_id"]
    minute = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M")
    for _ in range(3):
        r = requests.post(f"{API}/ww/heartbeat", headers=friend, timeout=T)
        assert r.status_code == 200 and r.json() == {"ok": True}
    cnt = _db().play_minutes.count_documents({"user_id": uid, "minute": {"$in": [minute, datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M")]}})
    assert 1 <= cnt <= 2
    assert requests.post(f"{API}/ww/heartbeat", timeout=T).status_code in (401, 403)


# ---- creator statements
def test_statements_empty(admin):
    r = requests.get(f"{API}/creators/statements", headers=admin, timeout=T)
    assert r.status_code == 200 and r.json() == []
    assert requests.get(f"{API}/creators/statements/2026-11.csv", headers=admin, timeout=T).status_code == 404
    assert requests.get(f"{API}/creators/statements/2026-11.xls", headers=admin, timeout=T).status_code == 404


def test_statements_with_sale(admin):
    db = _db()
    acct = db.creators.find_one({"user_id": ADMIN_ID, "mode": "test"})["account_id"]
    r = requests.put(f"{API}/admin/store/pack-portraits/creator", headers=admin, timeout=T, json={"creator_user_id": ADMIN_ID})
    assert r.status_code == 200, r.text
    sid = "cs_test_TEST_stmt_sale"
    db.payment_transactions.insert_one({"session_id": sid, "user_id": "user_5d82f366580f", "item_id": "pack-portraits",
                                        "title": "TEST_Illuminated Portrait Set", "amount": 2.99, "amount_total": 2.99,
                                        "payment_status": "paid", "status": "completed", "creator_account": acct,
                                        "created_at": "2026-11-15T10:00:00+00:00", "updated_at": "2026-11-15T10:00:00+00:00"})
    try:
        st = requests.get(f"{API}/creators/statements", headers=admin, timeout=T).json()
        nov = [m for m in st if m["month"] == "2026-11"][0]
        assert nov["gross"] == 2.99 and nov["share"] == 2.39
        c = requests.get(f"{API}/creators/statements/2026-11.csv", headers=admin, timeout=T)
        assert c.status_code == 200 and "text/csv" in c.headers["content-type"]
        assert "attachment" in c.headers.get("content-disposition", "")
        assert "2.99" in c.text and "2.39" in c.text and c.text.startswith("type,date,item")
        p = requests.get(f"{API}/creators/statements/2026-11.pdf", headers=admin, timeout=T)
        assert p.status_code == 200 and p.content[:4] == b"%PDF"
    finally:
        db.payment_transactions.delete_one({"session_id": sid})
        r = requests.put(f"{API}/admin/store/pack-portraits/creator", headers=admin, timeout=T, json={"creator_user_id": None})
        assert r.status_code == 200
        assert db.item_creators.count_documents({"item_id": "pack-portraits"}) == 0


# ---- storybook cover video
def test_storybook_cover_video(admin):
    if requests.get(f"{API}/ww/campaigns/{CID}", headers=admin, timeout=T).status_code == 404:
        pytest.skip("Fixture campaign was cleared by the 3.5.5 reset; needs a campaign with an animated result")
    r = requests.post(f"{API}/ww/campaigns/{CID}/shares", headers=admin, timeout=T, json={"mode": "live"})
    assert r.status_code in (200, 201), r.text
    sh = r.json().get("share_id")
    try:
        b = requests.get(f"{API}/public/stories/{sh}", timeout=T)
        assert b.status_code == 200 and b.json().get("cover_video")
        card = requests.get(f"{API}/s/{sh}", timeout=T)
        assert card.status_code == 200 and 'property="og:video"' in card.text
    finally:
        d = requests.delete(f"{API}/shares/{sh}", headers=admin, timeout=T)
        assert d.status_code in (200, 204)
    assert requests.get(f"{API}/public/stories/{sh}", timeout=T).status_code == 404
