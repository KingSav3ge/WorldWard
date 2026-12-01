# Iteration 9: iteration-8 fix verification (withdraw declaration, trashed share hidden, rid length,
# recorded-person name) + Stripe payments/billing/creator/admin endpoints.
import os
import uuid
import pytest
import requests

from test_worldward_engine import API, T, rid, login, hdr, admin_login, create_hyw, view, prepare, execute

ORIGIN = os.environ.get("REACT_APP_BACKEND_URL").rstrip("/")
CREATED = []


@pytest.fixture(scope="module")
def admin():
    return hdr(login(*admin_login()))


@pytest.fixture(scope="module")
def player():
    email = f"test_ww9_{uuid.uuid4().hex[:8]}@example.com"
    r = requests.post(f"{API}/auth/register", json={"email": email, "password": "Passw0rd!", "name": "TEST_ww9"}, timeout=T)
    assert r.status_code in (200, 201), r.text
    h = hdr(r.json().get("token") or login(email, "Passw0rd!"))
    yield h
    for cid in CREATED:
        requests.post(f"{API}/ww/campaigns/{cid}/trash", headers=h, timeout=T)
        requests.delete(f"{API}/ww/campaigns/{cid}", headers=h, timeout=T)


def mk(h, **kw):
    cid = create_hyw(h, **kw)
    CREATED.append(cid)
    return cid


# --- withdraw declaration (soft-lock fix)
class TestWithdrawDeclaration:
    def test_unresolved_then_withdraw_unlocks(self, player):
        cid = mk(player)
        v = view(player, cid)
        p = prepare(player, cid, v, op_id="record_player_action", intention="TEST I look for a ship captain")
        r = execute(player, cid, v, p["request_id"])
        assert r.status_code == 200 and r.json()["status"] == "declared_not_resolved", r.text
        v2 = view(player, cid)
        pd = v2.get("pending_declaration")
        assert pd, "pending_declaration expected"
        w = requests.post(f"{API}/ww/campaigns/{cid}/withdraw-declaration", headers=player, timeout=T, json={
            "actor": v2["actor_id"], "revision": v2["revision"], "request_id": rid(), "action_request_id": pd["request_id"]})
        assert w.status_code == 200, w.text
        print("withdraw response:", {k: w.json().get(k) for k in ("status", "revision")})
        v3 = view(player, cid)
        assert not v3.get("pending_declaration")
        listed = [c for c in v3["intent_control"]["capabilities"] if c["operation_id"] != "record_player_action"]
        assert len(listed) > 0

    def test_withdraw_ownership(self, player, admin):
        cid = mk(player)
        r = requests.post(f"{API}/ww/campaigns/{cid}/withdraw-declaration", headers=admin, timeout=T, json={
            "actor": "x", "revision": 0, "request_id": rid(), "action_request_id": rid()})
        # admin is a different user; ownership should hide it (404) unless admin can see all
        print("admin withdraw on other user campaign:", r.status_code)
        assert r.status_code in (403, 404)

    def test_withdraw_validation(self, player):
        cid = mk(player)
        r = requests.post(f"{API}/ww/campaigns/{cid}/withdraw-declaration", headers=player, timeout=T, json={"actor": "x"})
        assert r.status_code == 422
        v = view(player, cid)
        r = requests.post(f"{API}/ww/campaigns/{cid}/withdraw-declaration", headers=player, timeout=T, json={
            "actor": v["actor_id"], "revision": v["revision"], "request_id": rid(), "action_request_id": rid()})
        print("withdraw with nothing pending:", r.status_code, r.text[:200])
        assert 400 <= r.status_code < 500


# --- trashed share hidden, rid limit, Henry name
class TestOtherFixes:
    def test_trashed_live_share_hidden(self, player):
        cid = mk(player)
        v = view(player, cid)
        p = prepare(player, cid, v, title="Take the covered passage")
        assert execute(player, cid, v, p["request_id"]).status_code == 200
        sid = requests.post(f"{API}/ww/campaigns/{cid}/shares", headers=player, json={"mode": "live"}, timeout=T).json()["share_id"]
        assert requests.get(f"{API}/public/stories/{sid}", timeout=T).status_code == 200
        requests.post(f"{API}/ww/campaigns/{cid}/trash", headers=player, timeout=T)
        assert requests.get(f"{API}/public/stories/{sid}", timeout=T).status_code == 404
        assert "no longer shared" in requests.get(f"{API}/s/{sid}", timeout=T).text  # card is 200 by design
        requests.post(f"{API}/ww/campaigns/{cid}/restore", headers=player, timeout=T)
        # Owner's choice: links ended by Trash stay off after restore.
        assert requests.get(f"{API}/public/stories/{sid}", timeout=T).status_code == 404

    def test_snapshot_share_of_trashed(self, player):
        cid = mk(player)
        v = view(player, cid)
        p = prepare(player, cid, v, title="Take the covered passage")
        execute(player, cid, v, p["request_id"])
        r = requests.post(f"{API}/ww/campaigns/{cid}/shares", headers=player, json={"mode": "snapshot"}, timeout=T)
        print("snapshot share create:", r.status_code)
        if r.status_code != 200:
            pytest.skip("snapshot mode not supported")
        sid = r.json()["share_id"]
        requests.post(f"{API}/ww/campaigns/{cid}/trash", headers=player, timeout=T)
        st = requests.get(f"{API}/public/stories/{sid}", timeout=T).status_code
        print("snapshot share after trash:", st)
        requests.post(f"{API}/ww/campaigns/{cid}/restore", headers=player, timeout=T)

    def test_rid_length(self, player):
        o = requests.get(f"{API}/ww/starts/hyw-1415/options", headers=player, timeout=T).json()
        body = {"name": "TEST_hyw", "starting_scenario_id": o.get("default_scenario_id") or "individual",
                "selection_digest": o["selection_digest"], "creation_mode": "quick",
                "character": {"kind": "new", "name": "TEST_Will", "species": "human", "background": "", "opening_id": "quay-deadline-v1"}}
        r = requests.post(f"{API}/ww/starts/hyw-1415/create", headers=player, timeout=T, json={**body, "request_id": "a" * 61})
        assert r.status_code == 400, r.text
        r = requests.post(f"{API}/ww/starts/hyw-1415/create", headers=player, timeout=T, json={**body, "request_id": "a" * 59 + uuid.uuid4().hex[:1]})
        assert r.status_code == 200, r.text
        CREATED.append(r.json()["campaign_id"])


# --- Stripe payments / billing / creators / admin
class TestStripe:
    def test_checkout_one_off(self, player):
        r = requests.post(f"{API}/payments/checkout", headers=player, timeout=T, json={"item_id": "pack-portraits", "origin_url": ORIGIN})
        assert r.status_code == 200, r.text
        d = r.json()
        assert d["checkout_url"].startswith("https://") and d["session_id"].startswith("cs_")
        s = requests.get(f"{API}/payments/status/{d['session_id']}", timeout=T)
        assert s.status_code == 200, s.text
        assert s.json()["payment_status"] in ("pending", "unpaid") and s.json()["title"]

    def test_checkout_subscription(self, player):
        r = requests.post(f"{API}/payments/checkout", headers=player, timeout=T, json={"item_id": "sub-elevenlabs-narration", "origin_url": ORIGIN})
        print("subscription checkout:", r.status_code, r.text[:200])
        assert r.status_code == 200, r.text

    def test_checkout_validation(self, player):
        assert requests.post(f"{API}/payments/checkout", headers=player, timeout=T, json={"item_id": "nope", "origin_url": ORIGIN}).status_code == 400
        assert requests.post(f"{API}/payments/checkout", headers=player, timeout=T, json={"item_id": "pack-portraits", "origin_url": "javascript:x"}).status_code == 400
        assert requests.post(f"{API}/payments/checkout", timeout=T, json={"item_id": "pack-portraits", "origin_url": ORIGIN}).status_code == 401
        assert requests.get(f"{API}/payments/status/cs_fake_123", timeout=T).status_code == 404

    def test_admin_owned_item(self, admin):
        r = requests.post(f"{API}/payments/checkout", headers=admin, timeout=T, json={"item_id": "pack-portraits", "origin_url": ORIGIN})
        print("admin checkout:", r.status_code, r.text[:150])

    def test_webhook_unsigned(self):
        r = requests.post(f"{API}/webhook/stripe", data=b"{}", timeout=T)
        assert r.status_code in (400, 503)

    def test_billing(self, player):
        r = requests.get(f"{API}/billing/summary", headers=player, timeout=T)
        assert r.status_code == 200, r.text
        d = r.json()
        assert isinstance(d["payments"], list) and isinstance(d["invoices"], list) and "full_account" in d
        p = requests.post(f"{API}/billing/portal", headers=player, json={"origin_url": ORIGIN}, timeout=T)
        # With the owner's own key, an earlier checkout creates a Stripe customer, so the portal opens.
        if d["full_account"]:
            assert p.status_code in (200, 400)
            if p.status_code == 200:
                assert "billing.stripe.com" in p.json()["url"]
        else:
            assert p.status_code == 400 and p.json()["detail"]

    def test_creators(self, player):
        r = requests.get(f"{API}/creators/me", headers=player, timeout=T)
        assert r.status_code == 200 and r.json()["share"] == 0.8 and r.json()["connected"] is False
        o = requests.post(f"{API}/creators/onboard", headers=player, json={"origin_url": ORIGIN}, timeout=T)
        print("onboard:", o.status_code, o.text[:150])
        assert o.status_code in (200, 503)
        assert requests.post(f"{API}/creators/dashboard", headers=player, timeout=T).status_code == 400

    def test_admin_routes(self, admin, player):
        assert requests.get(f"{API}/admin/creators", headers=player, timeout=T).status_code == 403
        assert requests.put(f"{API}/admin/stripe/tax", headers=player, json={"enabled": True}, timeout=T).status_code == 403
        r = requests.get(f"{API}/admin/creators", headers=admin, timeout=T)
        assert r.status_code == 200 and "full_account" in r.json()
        assert requests.put(f"{API}/admin/store/sub-elevenlabs-narration/creator", headers=admin, json={"creator_user_id": "x"}, timeout=T).status_code == 400
        assert requests.put(f"{API}/admin/store/pack-portraits/creator", headers=admin, json={"creator_user_id": "nobody"}, timeout=T).status_code == 404
        w = requests.post(f"{API}/admin/stripe/webhook", headers=admin, json={"origin_url": ORIGIN}, timeout=T)
        print("admin webhook:", w.status_code)
        assert w.status_code in (200, 503)
