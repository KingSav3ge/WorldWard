# WorldWard 3.5.0 engine proxy (/api/ww) regression tests: library, setup, intent attempts,
# idempotency/recovery, communication, housekeeping, ownership, chronicle, storybook, regression.
import os
import uuid
import pytest
import requests

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL").rstrip("/")
API = f"{BASE_URL}/api"
T = 90


def rid():
    return "t" + uuid.uuid4().hex[:20]


def admin_login():
    """Admin username and password from backend/.env or the environment; never hard-coded."""
    from pathlib import Path
    from dotenv import dotenv_values
    env = {**dotenv_values(Path(__file__).resolve().parents[1] / ".env"), **os.environ}
    if not env.get("ADMIN_PASSWORD"):
        pytest.skip("Set ADMIN_USERNAME and ADMIN_PASSWORD (backend/.env) to run admin tests")
    return env.get("ADMIN_USERNAME") or "admin", env["ADMIN_PASSWORD"]


def login(email, pw):
    r = requests.post(f"{API}/auth/login", json={"email": email, "password": pw}, timeout=T)
    assert r.status_code == 200, r.text
    return r.json()["token"]


def hdr(tok):
    return {"Authorization": f"Bearer {tok}"}


@pytest.fixture(scope="module")
def admin():
    return hdr(login(*admin_login()))


@pytest.fixture(scope="module")
def player():
    email = f"test_ww_{uuid.uuid4().hex[:8]}@example.com"
    r = requests.post(f"{API}/auth/register", json={"email": email, "password": "Passw0rd!", "name": "TEST_ww"}, timeout=T)
    assert r.status_code in (200, 201), r.text
    return hdr(r.json().get("token") or login(email, "Passw0rd!"))


@pytest.fixture(scope="module")
def player2():
    email = f"test_ww2_{uuid.uuid4().hex[:8]}@example.com"
    r = requests.post(f"{API}/auth/register", json={"email": email, "password": "Passw0rd!", "name": "TEST_ww2"}, timeout=T)
    assert r.status_code in (200, 201), r.text
    return hdr(r.json().get("token") or login(email, "Passw0rd!"))


def create_hyw(h, opening="quay-deadline-v1", kind="new"):
    o = requests.get(f"{API}/ww/starts/hyw-1415/options", headers=h, timeout=T).json()
    if kind == "new":
        ch = {"kind": "new", "name": "TEST_Will", "species": "human", "background": ""}
    else:
        ch = {"kind": "existing", "actor_id": "HYW-HENRY-V"}
    if opening:
        ch["opening_id"] = opening
    r = requests.post(f"{API}/ww/starts/hyw-1415/create", headers=h, timeout=T, json={
        "name": "TEST_hyw", "starting_scenario_id": o.get("default_scenario_id") or "individual",
        "selection_digest": o["selection_digest"], "character": ch, "request_id": rid(), "creation_mode": "quick"})
    assert r.status_code == 200, r.text
    return r.json()["campaign_id"]


def view(h, cid):
    r = requests.get(f"{API}/ww/campaigns/{cid}", headers=h, timeout=T)
    assert r.status_code == 200, r.text
    return r.json()["view"]


def prepare(h, cid, v, title=None, op_id=None, intention=None):
    caps = v["intent_control"]["capabilities"]
    cap = next(c for c in caps if (title and c["title"] == title) or (op_id and c["operation_id"] == op_id))
    body = {"actor": v["actor_id"], "revision": v["revision"], "view_token": v["intent_control"]["view_token"],
            "request_id": rid(), "intention": intention or cap["authored_intention"] or "TEST intent", "capability_id": cap["capability_id"]}
    r = requests.post(f"{API}/ww/campaigns/{cid}/engine/intent/prepare", headers=h, json=body, timeout=T)
    assert r.status_code == 200, r.text
    return r.json()


def execute(h, cid, v, req):
    return requests.post(f"{API}/ww/campaigns/{cid}/engine/intent/execute", headers=h, timeout=T,
                         json={"actor": v["actor_id"], "request_id": req, "explicitly_accepted": True})


@pytest.fixture(scope="module")
def hyw(player):
    return create_hyw(player)


def ensure_turn(h, cid):
    # Classes may run on separate workers, so record a turn here if none exists yet.
    if not requests.get(f"{API}/ww/campaigns/{cid}/results", headers=h, timeout=T).json():
        v = view(h, cid)
        assert execute(h, cid, v, prepare(h, cid, v, title="Take the covered passage")["request_id"]).status_code == 200


# --- status & library
class TestLibrary:
    def test_status(self):
        r = requests.get(f"{API}/ww/status", timeout=T)
        assert r.status_code == 200 and r.json()["build"]["edition"] == "3.5.6"

    def test_library(self, admin):
        d = requests.get(f"{API}/ww/library", headers=admin, timeout=T).json()
        entries = [e for c in d["historical"] if "periods" in c for p in c["periods"] for e in p["entries"]]
        assert len(entries) == 37
        assert any(t["id"] == "R00" and t["ready"] for t in d["rise"]["templates"])

    def test_options_1415(self, admin):
        o = requests.get(f"{API}/ww/starts/hyw-1415/options", headers=admin, timeout=T).json()
        ids = [x["id"] for x in o["playable_openings"]]
        assert {"quay-delivery-v1", "quay-contact-v1", "quay-contact-decision-v1", "quay-deadline-v1"} <= set(ids)
        assert any(x["title"] == "Henry V at the embarkation area" for x in o["existing_character_openings"])

    def test_unknown_entry_404(self, admin):
        assert requests.get(f"{API}/ww/starts/nope/options", headers=admin, timeout=T).status_code == 404

    def test_auth_required(self):
        assert requests.get(f"{API}/ww/campaigns", timeout=T).status_code == 401


# --- intent attempts: prepare/withdraw/execute/idempotency/recovery
class TestIntent:
    def test_withdraw_commits_nothing(self, player, hyw):
        v = view(player, hyw)
        p = prepare(player, hyw, v, op_id="execute_player_scene_action")
        assert p["status"] == "prepared"
        v2 = view(player, hyw)
        assert v2["revision"] == v["revision"]

    def test_execute_status_and_no_double_commit(self, player, hyw):
        v = view(player, hyw)
        titles = [c["title"] for c in v["intent_control"]["capabilities"]]
        assert "Take the covered passage" in titles, titles
        p = prepare(player, hyw, v, title="Take the covered passage")
        r1 = execute(player, hyw, v, p["request_id"])
        assert r1.status_code == 200, r1.text
        d1 = r1.json()
        assert d1["status"] in ("completed_successfully", "completed_unsuccessfully")
        rev = view(player, hyw)["revision"]
        assert rev > v["revision"]
        # replay execute: same result, no new revision
        r2 = execute(player, hyw, v, p["request_id"])
        assert r2.status_code == 200, r2.text
        assert r2.json()["status"] == d1["status"] and r2.json().get("revision") == d1.get("revision")
        assert view(player, hyw)["revision"] == rev
        # status op returns original
        s = requests.post(f"{API}/ww/campaigns/{hyw}/engine/intent/status", headers=player, timeout=T,
                          json={"actor": v["actor_id"], "request_id": p["request_id"]})
        assert s.status_code == 200 and s.json()["status"] == d1["status"]
        res = requests.get(f"{API}/ww/campaigns/{hyw}/results", headers=player, timeout=T).json()
        assert len([x for x in res if x["request_id"] == p["request_id"]]) == 1
        nv = view(player, hyw)
        assert "Continue to the receiving desk" in [c["title"] for c in nv["intent_control"]["capabilities"]]

    def test_bad_request_id(self, player, hyw):
        v = view(player, hyw)
        cap = v["intent_control"]["capabilities"][1]
        r = requests.post(f"{API}/ww/campaigns/{hyw}/engine/intent/prepare", headers=player, timeout=T, json={
            "actor": v["actor_id"], "revision": v["revision"], "view_token": v["intent_control"]["view_token"],
            "request_id": "bad id!", "intention": "x", "capability_id": cap["capability_id"]})
        assert 400 <= r.status_code < 500

    def test_stale_revision_rejected(self, player, hyw):
        v = view(player, hyw)
        cap = next(c for c in v["intent_control"]["capabilities"] if c["operation_id"] != "record_player_action")
        r = requests.post(f"{API}/ww/campaigns/{hyw}/engine/intent/prepare", headers=player, timeout=T, json={
            "actor": v["actor_id"], "revision": v["revision"] - 1, "view_token": v["intent_control"]["view_token"],
            "request_id": rid(), "intention": cap["authored_intention"], "capability_id": cap["capability_id"]})
        assert 400 <= r.status_code < 500 or r.json().get("status") != "prepared"

    def test_record_unresolved_intent(self, player):
        cid = create_hyw(player)
        v = view(player, cid)
        p = prepare(player, cid, v, op_id="record_player_action", intention="TEST I look for a ship captain")
        r = execute(player, cid, v, p["request_id"])
        assert r.status_code == 200, r.text
        assert r.json()["status"] == "declared_not_resolved"
        v2 = view(player, cid)
        print("pending_declaration after unresolved:", bool(v2.get("pending_declaration")),
              "caps:", len(v2["intent_control"]["capabilities"]))


# --- henry V / reference-only
class TestStarts:
    def test_existing_henry(self, player):
        cid = create_hyw(player, opening="henry-1415-embarkation-v1", kind="existing")
        v = view(player, cid)
        assert v["character"]["name"] == "Henry V"

    def test_reference_only(self, player):
        cid = create_hyw(player, opening=None)
        v = view(player, cid)
        listed = [c for c in v["intent_control"]["capabilities"] if c["operation_id"] != "record_player_action"]
        assert listed == []


# --- rise + needs + communication
class TestRise:
    def test_rise_needs_and_speak(self, player):
        choices = {"founder_name": "TEST_Ada", "household_name": "TEST_Ada household", "settlement_name": "Fernhold",
                   "region_name": "Greywater Reach", "date_label": "Spring, Year 1", "company": "solo", "permission": "seek",
                   "supplies": "basic", "needs_profile": "rise-needs-1", "template_id": "R00"}
        pv = requests.post(f"{API}/ww/rise/preview", headers=player, json={"choices": choices}, timeout=T)
        assert pv.status_code == 200, pv.text
        pv = pv.json()
        r = requests.post(f"{API}/ww/rise/create", headers=player, timeout=T, json={
            "name": "TEST_rise", "choices": pv["choices"], "review_digest": pv["review_digest"], "request_id": rid(), "creation_mode": "quick"})
        assert r.status_code == 200, r.text
        cid = r.json()["campaign_id"]
        v = view(player, cid)
        titles = [c["title"] for c in v["intent_control"]["capabilities"]]
        for t in ("Feed your household", "Rest", "Ask Elin for relief", "Work on the footpath"):
            assert t in titles
        cc = v["communication_control"]
        ch = cc["channels"][0]
        body = {"actor": v["actor_id"], "revision": v["revision"], "view_token": cc["view_token"], "request_id": rid(),
                "command": "speak", "recipient": "elin", "channel_id": ch["channel_id"], "details": {}, "intention": "TEST Good morning, Steward."}
        params = {"variant": "intent"} if cc.get("intent_schema_version") == "irgs-supported-intent-1" else None
        p = requests.post(f"{API}/ww/campaigns/{cid}/engine/communication/prepare", headers=player, json=body, params=params, timeout=T)
        assert p.status_code == 200, p.text
        assert p.json()["status"] == "prepared"
        e = requests.post(f"{API}/ww/campaigns/{cid}/engine/communication/execute", headers=player, timeout=T,
                          json={"actor": v["actor_id"], "request_id": p.json()["request_id"], "explicitly_accepted": True})
        assert e.status_code == 200, e.text
        assert e.json()["status"] in ("completed_successfully", "completed_unsuccessfully")


# --- housekeeping, ownership, chronicle, shares
class TestHousekeeping:
    def test_ownership(self, player2, hyw):
        assert requests.get(f"{API}/ww/campaigns/{hyw}", headers=player2, timeout=T).status_code == 404
        assert requests.post(f"{API}/ww/campaigns/{hyw}/engine/intent/status", headers=player2, json={}, timeout=T).status_code == 404
        assert requests.post(f"{API}/ww/campaigns/{hyw}/trash", headers=player2, timeout=T).status_code == 404

    def test_chronicle(self, player, hyw):
        r = requests.get(f"{API}/ww/campaigns/{hyw}/chronicle", headers=player, timeout=T)
        assert r.status_code == 200, r.text
        print("chronicle keys", list(r.json().keys()))

    def test_share(self, player, hyw):
        ensure_turn(player, hyw)
        r = requests.post(f"{API}/ww/campaigns/{hyw}/shares", headers=player, json={"mode": "live"}, timeout=T)
        assert r.status_code == 200
        sid = r.json()["share_id"]
        b = requests.get(f"{API}/public/stories/{sid}", timeout=T).json()
        assert b["turns"] >= 1 and b["chapters"][0]["entries"][0]["text"]

    def test_lifecycle(self, player):
        cid = create_hyw(player)
        v = view(player, cid)
        assert requests.post(f"{API}/ww/campaigns/{cid}/archive", headers=player, timeout=T).json()["status"] == "archived"
        cap = v["intent_control"]["capabilities"][1]
        r = requests.post(f"{API}/ww/campaigns/{cid}/engine/intent/prepare", headers=player, timeout=T, json={
            "actor": v["actor_id"], "revision": v["revision"], "view_token": v["intent_control"]["view_token"],
            "request_id": rid(), "intention": "x", "capability_id": cap["capability_id"]})
        assert r.status_code == 400
        assert execute(player, cid, v, rid()).status_code == 400
        assert requests.post(f"{API}/ww/campaigns/{cid}/restore", headers=player, timeout=T).json()["status"] == "active"
        assert requests.delete(f"{API}/ww/campaigns/{cid}", headers=player, timeout=T).status_code == 400
        assert requests.post(f"{API}/ww/campaigns/{cid}/trash", headers=player, timeout=T).json()["status"] == "trashed"
        assert requests.get(f"{API}/ww/campaigns/{cid}", headers=player, timeout=T).json()["view"] is None
        assert requests.post(f"{API}/ww/campaigns/{cid}/restore", headers=player, timeout=T).json()["status"] == "active"
        assert view(player, cid)["revision"] >= 0
        requests.post(f"{API}/ww/campaigns/{cid}/trash", headers=player, timeout=T)
        assert requests.delete(f"{API}/ww/campaigns/{cid}", headers=player, timeout=T).status_code == 200
        assert requests.get(f"{API}/ww/campaigns/{cid}", headers=player, timeout=T).status_code == 404


# --- AI presentation (never commits)
class TestAI:
    def test_suggest_and_narrate(self, player, hyw):
        ensure_turn(player, hyw)
        rev = view(player, hyw)["revision"]
        s = requests.post(f"{API}/ww/campaigns/{hyw}/suggest", headers=player, json={}, timeout=T)
        assert s.status_code == 200, s.text
        caps = [c["capability_id"] for c in view(player, hyw)["intent_control"]["capabilities"]]
        assert s.json()["capability_id"] in caps and s.json()["reason"]
        res = requests.get(f"{API}/ww/campaigns/{hyw}/results", headers=player, timeout=T).json()
        n = requests.post(f"{API}/ww/campaigns/{hyw}/results/{res[0]['request_id']}/narrate", headers=player, timeout=T)
        assert n.status_code == 200, n.text
        assert n.json()["narration"]
        assert view(player, hyw)["revision"] == rev


# --- regression
class TestRegression:
    def test_store_and_wishlist(self, admin):
        paths = [r for r in ("/store/items", "/store", "/catalogue", "/wishlist") ]
        out = {p: requests.get(f"{API}{p}", headers=admin, timeout=T).status_code for p in paths}
        print(out)
        assert any(v == 200 for v in out.values())
