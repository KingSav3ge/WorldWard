# Iteration 12: What's new note, simulated checkout retired (410), admin refund rows/validation,
# trash ends shares (restore keeps them off, new share works).
import os
import uuid
import pytest
import requests
from dotenv import load_dotenv
from pymongo import MongoClient

from test_worldward_engine import API, T, login, hdr, admin_login, create_hyw, view, prepare, execute

load_dotenv("/app/backend/.env")
ORIGIN = os.environ.get("REACT_APP_BACKEND_URL").rstrip("/")
mdb = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]


def new_player():
    email = f"test_it12_{uuid.uuid4().hex[:8]}@example.com"
    r = requests.post(f"{API}/auth/register", json={"email": email, "password": "Passw0rd!", "name": "TEST_it12"}, timeout=T)
    assert r.status_code in (200, 201), r.text
    return hdr(r.json().get("token") or login(email, "Passw0rd!"))


@pytest.fixture(scope="module")
def admin():
    return hdr(login(*admin_login()))


# --- What's new note
class TestWhatsNew:
    def test_show_dismiss_per_user(self):
        a, b = new_player(), new_player()
        r = requests.get(f"{API}/ww/whats-new", headers=a, timeout=T)
        assert r.status_code == 200
        d = r.json()
        assert d["version"] == "3.5.6" and d["show"] is True
        assert d["notes"].startswith("# WorldWard 3.5.6 Pre-Alpha: web app joins main")
        with open("/app/worldward_notes/CHANGES_3_5_6.md") as f:
            assert d["notes"] == f.read()
        x = requests.post(f"{API}/ww/whats-new/dismiss", headers=a, timeout=T)
        assert x.status_code == 200 and x.json()["version"] == "3.5.6"
        assert requests.get(f"{API}/ww/whats-new", headers=a, timeout=T).json()["show"] is False
        assert requests.get(f"{API}/ww/whats-new", headers=b, timeout=T).json()["show"] is True

    def test_auth_required(self):
        assert requests.get(f"{API}/ww/whats-new", timeout=T).status_code == 401
        assert requests.post(f"{API}/ww/whats-new/dismiss", timeout=T).status_code == 401


# --- simulated checkout retired
class TestStore:
    def test_simulated_checkout_410(self):
        h = new_player()
        before = requests.get(f"{API}/store/entitlements", headers=h, timeout=T).json()
        for prov in ("paypal", "paystack", "razorpay", "stripe"):
            r = requests.post(f"{API}/store/checkout", headers=h, timeout=T, json={"item_id": "pack-portraits", "provider": prov})
            assert r.status_code == 410, r.text
            assert "coming soon" in r.json()["detail"].lower()
        assert requests.get(f"{API}/store/entitlements", headers=h, timeout=T).json() == before
        assert requests.get(f"{API}/store/orders", headers=h, timeout=T).json() == []

    def test_stripe_checkout_url(self):
        h = new_player()
        r = requests.post(f"{API}/payments/checkout", headers=h, timeout=T, json={"item_id": "pack-portraits", "origin_url": ORIGIN})
        assert r.status_code == 200, r.text
        assert "checkout.stripe.com" in r.json()["checkout_url"]


# --- admin refunds
class TestAdminRefunds:
    def _tx(self, uid, **kw):
        sid = f"cs_TEST_it12_{uuid.uuid4().hex[:10]}"
        mdb.payment_transactions.insert_one({"session_id": sid, "user_id": uid, "item_id": "pack-portraits", "title": "TEST_it12",
                                             "amount_total": 2.99, "created_at": "2026-12-01T10:00:00+00:00", **kw})
        return sid

    def test_rows_and_validation(self, admin):
        uid = requests.get(f"{API}/auth/me", headers=admin, timeout=T).json()["user_id"]
        part = self._tx(uid, payment_status="partially_refunded", refunded_amount=1.0)
        full = self._tx(uid, payment_status="refunded", refunded_amount=2.99)
        try:
            rows = {r["session_id"]: r for r in requests.get(f"{API}/admin/payments", headers=admin, timeout=T).json()}
            p, f = rows[part], rows[full]
            assert p["remaining"] == 1.99 and p["refundable"] is True
            assert 0 <= p["suggested_refund"] <= 1.99
            assert f["remaining"] == 0 and f["refundable"] is False and f["suggested_refund"] == 0
            for amt in (2.5, 0, -1):
                r = requests.post(f"{API}/admin/payments/{part}/refund", headers=admin, json={"amount": amt}, timeout=T)
                assert r.status_code == 400, (amt, r.text)
            r = requests.post(f"{API}/admin/payments/{full}/refund", headers=admin, json={"amount": 1}, timeout=T)
            assert r.status_code == 400
            # nothing changed
            assert mdb.payment_transactions.find_one({"session_id": part})["refunded_amount"] == 1.0
        finally:
            mdb.payment_transactions.delete_many({"session_id": {"$in": [part, full]}})

    def test_cs_test_refundcheck_full(self, admin):
        rows = {r["session_id"]: r for r in requests.get(f"{API}/admin/payments", headers=admin, timeout=T).json()}
        if "cs_test_refundcheck" not in rows:
            pytest.skip("cs_test_refundcheck missing")
        r = rows["cs_test_refundcheck"]
        print("refundcheck row:", r)
        assert r["refundable"] is False and r["remaining"] == 0

    def test_non_admin_403(self):
        h = new_player()
        assert requests.get(f"{API}/admin/payments", headers=h, timeout=T).status_code == 403
        assert requests.post(f"{API}/admin/payments/cs_x/refund", headers=h, json={"amount": 1}, timeout=T).status_code == 403


# --- trash ends shares
class TestTrashShares:
    def test_trash_restore_new_share(self):
        h = new_player()
        cid = create_hyw(h)
        try:
            v = view(h, cid)
            p = prepare(h, cid, v, title="Take the covered passage")
            assert execute(h, cid, v, p["request_id"]).status_code == 200
            sid = requests.post(f"{API}/ww/campaigns/{cid}/shares", headers=h, json={"mode": "live"}, timeout=T).json()["share_id"]
            assert requests.get(f"{API}/public/stories/{sid}", timeout=T).status_code == 200
            assert requests.post(f"{API}/ww/campaigns/{cid}/trash", headers=h, timeout=T).status_code == 200
            assert requests.get(f"{API}/public/stories/{sid}", timeout=T).status_code == 404
            assert "no longer shared" in requests.get(f"{API}/s/{sid}", timeout=T).text
            shares = requests.get(f"{API}/ww/campaigns/{cid}/shares", headers=h, timeout=T).json()
            assert all(s["share_id"] != sid for s in shares)
            assert requests.post(f"{API}/ww/campaigns/{cid}/restore", headers=h, timeout=T).status_code == 200
            assert requests.get(f"{API}/public/stories/{sid}", timeout=T).status_code == 404
            r = requests.post(f"{API}/ww/campaigns/{cid}/shares", headers=h, json={"mode": "live"}, timeout=T)
            assert r.status_code in (200, 201), r.text
            sid2 = r.json()["share_id"]
            assert sid2 != sid
            assert requests.get(f"{API}/public/stories/{sid2}", timeout=T).status_code == 200
        finally:
            requests.post(f"{API}/ww/campaigns/{cid}/trash", headers=h, timeout=T)
            requests.delete(f"{API}/ww/campaigns/{cid}", headers=h, timeout=T)
