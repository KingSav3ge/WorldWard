"""WorldWard bridge: every gameplay decision comes from the official Fulcrum Engine host (worldward/WorldWard).

This app keeps accounts, ownership, presentation extras (AI narration, suggestions, painting, voice)
and housekeeping. It never resolves, schedules or invents a game outcome.
"""
import os
import re
import asyncio
import logging
import subprocess
from pathlib import Path
from typing import Optional

import httpx
from fastapi import APIRouter, HTTPException, Depends, Request, UploadFile, File
from pydantic import BaseModel

from db import db, now_iso, new_id, put_object, MIME_TYPES, APP_NAME
import auth
import ai_services as ai

logger = logging.getLogger("irgs.worldward")
router = APIRouter(prefix="/api/ww")

ROOT = Path(os.environ["WORLDWARD_ROOT"])
PORT = int(os.environ["WORLDWARD_PORT"])
SAVES = os.environ["WORLDWARD_SAVES"]
BASE = f"http://127.0.0.1:{PORT}/api/"
HOST_HEADER = f"127.0.0.1:{PORT}"
RID = re.compile(r"^[A-Za-z0-9_-]{1,60}$")
HYW_COVER = "https://images.pexels.com/photos/2873895/pexels-photo-2873895.jpeg?auto=compress&cs=tinysrgb&dpr=2&h=650&w=940"
RISE_COVER = "https://images.unsplash.com/photo-1580699692353-c8e4d6372a89?crop=entropy&cs=srgb&fm=jpg&q=85&w=1600"
_state = {"token": None, "proc": None, "library": None}
_locks: dict = {}


# ---------------------------------------------------------------- host process
async def _probe() -> Optional[dict]:
    try:
        async with httpx.AsyncClient(timeout=5) as c:
            r = await c.get(BASE + "campaigns", headers={"Host": HOST_HEADER})
            return r.json() if r.status_code == 200 else None
    except httpx.HTTPError:
        return None


REFRESH_STATUS = Path(SAVES).parent / "refresh_status.json"


async def refresh_engine():
    """Once per backend start: stage the newest WorldWard main; swap it in only if it verifies and starts.
    If the swapped-in engine then fails to serve, the previous engine is put back and restarted."""
    try:
        await asyncio.to_thread(subprocess.run, ["sh", "/app/scripts/refresh_worldward.sh"], timeout=900)
    except Exception as e:
        logger.error(f"engine refresh failed: {e}")
    st = refresh_status()
    if st.get("state") == "updated":
        before = (await _probe() or {}).get("campaigns")
        subprocess.run(["pkill", "-f", "emergent_host.py"])
        _state["token"] = _state["library"] = None
        await asyncio.sleep(2)
        await ensure_host()
        after = await _probe()
        if not after or (before is not None and len(after.get("campaigns") or []) != len(before)):
            await _roll_back(st.get("detail"))
        else:
            logger.info(f"Engine updated to main {st.get('detail')}")
    await ensure_host()


async def _roll_back(commit: Optional[str]):
    import json
    prev = Path(SAVES).parent / "worldward.prev"
    logger.error(f"Engine main {commit} did not serve the saved campaigns; restoring the previous engine")
    subprocess.run(["pkill", "-f", "emergent_host.py"])
    _state["token"] = _state["library"] = None
    await asyncio.sleep(2)
    if prev.is_dir():
        failed = Path(SAVES).parent / "worldward.failed"
        subprocess.run(["rm", "-rf", str(failed)])
        ROOT.rename(failed)
        prev.rename(ROOT)
    REFRESH_STATUS.write_text(json.dumps({"state": "failed", "detail": f"main {commit} failed after the swap; the previous engine was restored",
                                          "checked_at": now_iso()}))
    await ensure_host()


def refresh_status() -> dict:
    import json
    try:
        return json.loads(REFRESH_STATUS.read_text())
    except (OSError, ValueError):
        return {}


async def ensure_host():
    """Start (or reuse) the official host. It keeps running across backend reloads."""
    if await _probe():
        return
    await asyncio.to_thread(subprocess.run, ["sh", "/app/scripts/setup_worldward.sh"], check=True)
    Path(SAVES).mkdir(parents=True, exist_ok=True)
    log = open("/var/log/supervisor/worldward.log", "ab")
    _state["proc"] = subprocess.Popen(
        ["python3", "-B", str(ROOT / "emergent_host.py")], cwd=str(ROOT), stdout=log, stderr=log,
        env={**os.environ, "WORLDWARD_PORT": str(PORT), "WORLDWARD_SAVES": SAVES}, start_new_session=True)
    for _ in range(90):
        await asyncio.sleep(1)
        if await _probe():
            logger.info("WorldWard host is ready")
            return
    logger.error("WorldWard host did not start; see /var/log/supervisor/worldward.log")


async def _token(refresh=False) -> str:
    if refresh or not _state["token"]:
        data = await _probe()
        if not data:
            await ensure_host()
            data = await _probe()
        if not data:
            raise HTTPException(status_code=503, detail="The WorldWard engine is starting. Try again in a moment.")
        _state["token"] = data["token"]
        _state["build"] = data.get("build")
    return _state["token"]


async def host(path: str, body: Optional[dict] = None, params: Optional[dict] = None, ok404=False):
    for attempt in (0, 1):
        headers = {"Host": HOST_HEADER, "X-IRGS-Token": await _token(refresh=attempt == 1)}
        try:
            async with httpx.AsyncClient(timeout=60) as c:
                if body is None:
                    r = await c.get(BASE + path, headers=headers, params=params)
                else:
                    r = await c.post(BASE + path, headers=headers, json=body)
        except httpx.HTTPError:
            _state["token"] = None
            if attempt:
                raise HTTPException(status_code=503, detail="The WorldWard engine is unavailable. Your last request is kept; recover it shortly.")
            await ensure_host()
            continue
        data = r.json()
        if r.status_code == 403 and "session" in str(data.get("error", "")) and not attempt:
            continue
        if r.status_code >= 400:
            if r.status_code == 404 and ok404:
                return None
            raise HTTPException(status_code=r.status_code if r.status_code < 500 else 503,
                                detail=data.get("error") or "The engine rejected this request. Nothing was changed.")
        return data


# ---------------------------------------------------------------- ownership
async def _owned(cid: str, user: dict, writable=False) -> dict:
    doc = await db.ww_campaigns.find_one({"campaign_id": cid, "user_id": user["user_id"], "status": {"$ne": "deleted"}}, {"_id": 0})
    if not doc:
        raise HTTPException(status_code=404, detail="Campaign not found")
    if writable and doc["status"] != "active":
        raise HTTPException(status_code=400, detail=f"This campaign is {doc['status']}. Restore it before playing.")
    return doc


def _lock(cid):
    return _locks.setdefault(cid, asyncio.Lock())


def _rid(user: dict, rid: str) -> str:
    if not isinstance(rid, str) or not RID.match(rid):
        raise HTTPException(status_code=400, detail="A stable request identity is required")
    return f"{user['user_id']}-{rid}"


async def _library() -> dict:
    if not _state["library"]:
        lib = await host("content-library")
        rise = await host("rise/templates")
        _state["library"] = {"historical": lib["campaigns"], "rise": rise}
    return _state["library"]


async def _entry(entry_id: str) -> dict:
    for c in (await _library())["historical"]:
        for p in c.get("periods", []):
            for e in p["entries"]:
                if e["id"] == entry_id:
                    if not e.get("playable"):
                        raise HTTPException(status_code=400, detail="This dated start is a reference only")
                    return {**e, "campaign_title": c["title"]}
    raise HTTPException(status_code=404, detail="Starting point not found")


def _base(e: dict) -> dict:
    return {k: e[k] for k in ("profile_id", "scenario_id", "snapshot_sha256")} | {"entry_id": e["id"]}


def _meta_out(d: dict) -> dict:
    return {k: d.get(k) for k in ("campaign_id", "name", "kind", "entry_id", "entry_title", "theme", "status",
                                  "creation_mode", "created_at", "updated_at", "cover_image", "turns", "character_name")} | \
        {"portrait_url": _file_url(d.get("portrait_path"))}


def _file_url(path):
    return f"/api/files/{path}" if path else None


# ---------------------------------------------------------------- library & setup
class CreateIn(BaseModel):
    name: str
    starting_scenario_id: str = "individual"
    selection_digest: str
    character: dict
    request_id: str
    creation_mode: str = "detailed"


class RisePreviewIn(BaseModel):
    choices: dict


class RiseCreateIn(BaseModel):
    name: str
    choices: dict
    review_digest: str
    request_id: str
    creation_mode: str = "detailed"


@router.get("/status")
async def status():
    await _token()
    return {"ready": True, "build": _state.get("build"), "refresh": refresh_status()}


@router.get("/library")
async def library(user: dict = Depends(auth.get_current_user)):
    lib = await _library()
    return {**lib, "build": _state.get("build"), "refresh": refresh_status(), "covers": {"historical": HYW_COVER, "rise": RISE_COVER}}

NOTES_DIR = Path(__file__).resolve().parents[1] / "worldward_notes"


@router.get("/whats-new")
async def whats_new(user: dict = Depends(auth.get_current_user)):
    """Official release notes for the running edition, until this player closes them."""
    await _token()
    ed = (_state.get("build") or {}).get("edition")
    f = NOTES_DIR / f"CHANGES_{(ed or '').replace('.', '_')}.md"
    if not ed or not f.exists():
        return {"version": ed, "notes": None, "show": False}
    seen = (await db.users.find_one({"user_id": user["user_id"]}, {"_id": 0, "whats_new_seen": 1}) or {}).get("whats_new_seen")
    return {"version": ed, "notes": f.read_text(), "show": seen != ed}


@router.get("/release-notes")
async def release_notes(user: dict = Depends(auth.get_current_user)):
    """Official notes for every edition this app has run, newest first."""
    out = []
    for f in NOTES_DIR.glob("CHANGES_*.md"):
        ver = f.stem[len("CHANGES_"):].replace("_", ".")
        out.append({"version": ver, "notes": f.read_text()})
    return sorted(out, key=lambda n: [int(x) if x.isdigit() else 0 for x in n["version"].split(".")], reverse=True)


@router.post("/whats-new/dismiss")
async def whats_new_dismiss(user: dict = Depends(auth.get_current_user)):
    ed = (_state.get("build") or {}).get("edition")
    if not ed:
        raise HTTPException(status_code=503, detail="The engine is starting. Try again in a moment.")
    await db.users.update_one({"user_id": user["user_id"]}, {"$set": {"whats_new_seen": ed}})
    return {"ok": True, "version": ed}



@router.get("/starts/{entry_id}/options")
async def start_options(entry_id: str, starting_scenario_id: str = "individual", user: dict = Depends(auth.get_current_user)):
    e = await _entry(entry_id)
    return {**await host("starting-options", params={**_base(e), "starting_scenario_id": starting_scenario_id}),
            "entry": {k: e.get(k) for k in ("id", "year", "title", "description", "opening_date", "campaign_title", "readiness")}}


@router.get("/starts/{entry_id}/preview")
async def start_preview(entry_id: str, request: Request, user: dict = Depends(auth.get_current_user)):
    e = await _entry(entry_id)
    allowed = ("starting_scenario_id", "selection_digest", "character_kind", "species", "opening_id", "actor_id", "entity_id")
    params = {k: v for k, v in request.query_params.items() if k in allowed}
    return await host("starting-preview", params={**_base(e), **params})


async def _register(user, cid, name, kind, body_mode, extra):
    meta = {"campaign_id": cid, "user_id": user["user_id"], "name": name.strip()[:100], "kind": kind, "status": "active",
            "creation_mode": body_mode if body_mode in ("quick", "guided", "detailed") else "detailed",
            "created_at": now_iso(), "updated_at": now_iso(), "turns": 0, **extra}
    await db.ww_campaigns.update_one({"campaign_id": cid}, {"$setOnInsert": meta}, upsert=True)
    return await db.ww_campaigns.find_one({"campaign_id": cid}, {"_id": 0})


async def _claim(cid: str, user: dict):
    other = await db.ww_campaigns.find_one({"campaign_id": cid, "user_id": {"$ne": user["user_id"]}})
    if other:
        raise HTTPException(status_code=409, detail="Campaign identity collision; nothing was changed")


@router.post("/starts/{entry_id}/create")
async def start_create(entry_id: str, body: CreateIn, user: dict = Depends(auth.get_current_user)):
    e = await _entry(entry_id)
    res = await host("create", {**_base(e), "name": body.name, "starting_scenario_id": body.starting_scenario_id,
                                "selection_digest": body.selection_digest, "character": body.character,
                                "request_id": _rid(user, body.request_id)})
    await _claim(res["id"], user)
    who = body.character.get("name") if body.character.get("kind") == "new" else None
    doc = await _register(user, res["id"], body.name, "historical", body.creation_mode,
                          {"entry_id": e["id"], "entry_title": f"{e['year']} · {e['title']}", "theme": "manuscript",
                           "cover_image": HYW_COVER, "character_name": who})
    return {**_meta_out(doc), "replayed": bool(res.get("creation_replayed")), "host_status": res.get("status", "active")}


@router.post("/rise/preview")
async def rise_preview(body: RisePreviewIn, user: dict = Depends(auth.get_current_user)):
    return await host("rise/preview", {"choices": body.choices})


@router.post("/rise/create")
async def rise_create(body: RiseCreateIn, user: dict = Depends(auth.get_current_user)):
    res = await host("rise/create", {"name": body.name, "choices": body.choices, "review_digest": body.review_digest,
                                     "request_id": _rid(user, body.request_id)})
    await _claim(res["id"], user)
    doc = await _register(user, res["id"], body.name, "rise", body.creation_mode,
                          {"entry_id": body.choices.get("template_id", "R00"), "entry_title": "The Rise of… You · Greywater Reach",
                           "theme": "settlement", "cover_image": RISE_COVER, "character_name": body.choices.get("founder_name"),
                           "needs_profile": body.choices.get("needs_profile")})
    return {**_meta_out(doc), "replayed": bool(res.get("creation_replayed"))}


# ---------------------------------------------------------------- campaigns
@router.get("/campaigns")
async def list_campaigns(user: dict = Depends(auth.get_current_user)):
    docs = await db.ww_campaigns.find({"user_id": user["user_id"], "status": {"$ne": "deleted"}}, {"_id": 0}) \
        .sort("updated_at", -1).to_list(200)
    return [_meta_out(d) for d in docs]


async def _results(cid: str) -> dict:
    docs = await db.ww_results.find({"campaign_id": cid}, {"_id": 0}).to_list(2000)
    return {d["request_id"]: {"narration": d.get("narration"), "image_url": _file_url(d.get("image_path"))} for d in docs}


@router.get("/campaigns/{cid}")
async def get_campaign(cid: str, actor_id: Optional[str] = None, user: dict = Depends(auth.get_current_user)):
    meta = await _owned(cid, user)
    if meta["status"] == "trashed":
        return {"meta": _meta_out(meta), "view": None, "extras": {}}
    view = await host(f"playthrough/{cid}", params={"actor_id": actor_id} if actor_id else None)
    if not meta.get("character_name") and view.get("character"):
        await db.ww_campaigns.update_one({"campaign_id": cid}, {"$set": {"character_name": view["character"].get("name")}})
    return {"meta": _meta_out(meta), "view": view, "extras": await _results(cid)}


FAMILIES = {"intent": "intent", "communication": "communication", "process": "process"}


async def _record(cid: str, user: dict, family: str, res: dict):
    if res.get("status") not in ("completed_successfully", "completed_unsuccessfully") or not res.get("request_id"):
        return
    text = (res.get("presentation") or {}).get("text") or (res.get("outcome") or {}).get("summary") or ""
    await db.ww_results.update_one({"campaign_id": cid, "request_id": res["request_id"]}, {"$setOnInsert": {
        "campaign_id": cid, "request_id": res["request_id"], "user_id": user["user_id"], "family": family,
        "declaration": res.get("declaration") or res.get("intention"), "text": text, "status": res["status"],
        "elapsed": res.get("elapsed_time"), "revision": res.get("revision"), "created_at": now_iso()}}, upsert=True)
    turns = await db.ww_results.count_documents({"campaign_id": cid})
    await db.ww_campaigns.update_one({"campaign_id": cid}, {"$set": {"updated_at": now_iso(), "turns": turns}})
    if turns > 1 and (turns - 1) % CHAPTER_SIZE == 0:
        import emails
        task = asyncio.create_task(emails.notify_new_chapter(cid, (turns - 1) // CHAPTER_SIZE + 1))
        _bg_tasks.add(task)
        task.add_done_callback(_bg_tasks.discard)


_bg_tasks: set = set()  # keeps fire-and-forget tasks alive until they finish


CHAPTER_SIZE = 8  # entries per storybook chapter (build_storybook)


class FollowOut(BaseModel):
    following: bool
    can_follow: bool


async def _live_share(share_id: str) -> dict:
    share = await db.shares.find_one({"share_id": share_id, "active": True, "campaign_id": {"$exists": True}}, {"_id": 0})
    if not share:
        raise HTTPException(status_code=404, detail="This storybook is no longer shared")
    return share


@router.get("/stories/{share_id}/follow", response_model=FollowOut)
async def follow_status(share_id: str, user: dict = Depends(auth.get_current_user)):
    share = await _live_share(share_id)
    f = await db.story_follows.find_one({"share_id": share_id, "user_id": user["user_id"]}, {"_id": 0})
    return {"following": bool(f), "can_follow": share["mode"] == "live" and share["user_id"] != user["user_id"]}


@router.post("/stories/{share_id}/follow", response_model=FollowOut)
async def follow(share_id: str, request: Request, user: dict = Depends(auth.get_current_user)):
    share = await _live_share(share_id)
    if share["mode"] != "live":
        raise HTTPException(status_code=400, detail="Only live storybooks get new chapters")
    if share["user_id"] == user["user_id"]:
        raise HTTPException(status_code=400, detail="This is your own storybook")
    host_name = (request.headers.get("x-forwarded-host") or request.headers.get("host", "")).split(",")[0].strip()
    await db.story_follows.update_one({"share_id": share_id, "user_id": user["user_id"]}, {"$set": {
        "share_id": share_id, "user_id": user["user_id"], "origin": f"https://{host_name}", "created_at": now_iso()}}, upsert=True)
    return {"following": True, "can_follow": True}


@router.delete("/stories/{share_id}/follow", response_model=FollowOut)
async def unfollow(share_id: str, user: dict = Depends(auth.get_current_user)):
    await db.story_follows.delete_one({"share_id": share_id, "user_id": user["user_id"]})
    return {"following": False, "can_follow": True}


class WithdrawIn(BaseModel):
    actor: str
    revision: int
    request_id: str
    action_request_id: str


@router.post("/campaigns/{cid}/withdraw-declaration")
async def withdraw_declaration(cid: str, body: WithdrawIn, user: dict = Depends(auth.get_current_user)):
    await _owned(cid, user, writable=True)
    async with _lock(cid):
        return await host("withdraw-declaration", {"id": cid, **body.model_dump()})


@router.post("/campaigns/{cid}/engine/{family}/{op}")
async def engine_op(cid: str, family: str, op: str, request: Request, variant: Optional[str] = None,
                    user: dict = Depends(auth.get_current_user)):
    if family not in FAMILIES or op not in ("prepare", "execute", "status"):
        raise HTTPException(status_code=404, detail="Not found")
    await _owned(cid, user, writable=op != "status")
    body = await request.json()
    if not isinstance(body, dict):
        raise HTTPException(status_code=400, detail="Submit a JSON object")
    body["id"] = cid
    path = f"{family}/{op}"
    if family == "communication" and op == "prepare" and variant == "intent":
        path = "communication/intent/prepare"
    async with _lock(cid):
        res = await host(path, body)
        if op in ("execute", "status"):
            await _record(cid, user, family, res)
    return res


@router.get("/campaigns/{cid}/results/{request_id}")
async def recover_result(cid: str, request_id: str, actor_id: Optional[str] = None, user: dict = Depends(auth.get_current_user)):
    await _owned(cid, user)
    return await host(f"action-result/{cid}/{request_id}", params={"actor_id": actor_id} if actor_id else None)


@router.get("/campaigns/{cid}/chronicle")
async def chronicle(cid: str, request: Request, user: dict = Depends(auth.get_current_user)):
    await _owned(cid, user)
    params = {k: v for k, v in request.query_params.items() if k in ("actor_id", "area", "q", "limit", "cursor")}
    return await host(f"chronicle/{cid}", params=params)


@router.get("/campaigns/{cid}/results")
async def list_results(cid: str, user: dict = Depends(auth.get_current_user)):
    await _owned(cid, user)
    docs = await db.ww_results.find({"campaign_id": cid}, {"_id": 0}).sort("created_at", 1).to_list(2000)
    return [{**{k: d.get(k) for k in ("request_id", "family", "declaration", "text", "status", "elapsed", "narration", "created_at")},
             "image_url": _file_url(d.get("image_path")), "video_url": _file_url(d.get("video_path"))} for d in docs]


async def _revision(cid: str, trashed=False) -> int:
    rows = (await host("trash"))["campaigns"] if trashed else (await host("campaigns"))["campaigns"]
    row = next((r for r in rows if r["id"] == cid), None)
    if not row:
        raise HTTPException(status_code=404, detail="The engine has no such saved campaign")
    return row["revision"]


@router.post("/campaigns/{cid}/trash")
async def trash(cid: str, user: dict = Depends(auth.get_current_user)):
    meta = await _owned(cid, user)
    if meta["status"] == "trashed":
        return _meta_out(meta)
    async with _lock(cid):
        await host("delete", {"id": cid, "revision": await _revision(cid)})
        await db.ww_campaigns.update_one({"campaign_id": cid}, {"$set": {"status": "trashed", "updated_at": now_iso()}})
        # Shared storybook links stop for good; restoring the campaign does not bring them back.
        await db.shares.update_many({"campaign_id": cid, "active": True}, {"$set": {"active": False, "ended_by": "trash", "ended_at": now_iso()}})
    return _meta_out(await _owned(cid, user))


@router.post("/campaigns/{cid}/restore")
async def restore(cid: str, user: dict = Depends(auth.get_current_user)):
    meta = await _owned(cid, user)
    async with _lock(cid):
        if meta["status"] == "trashed":
            await host("restore", {"id": cid, "revision": await _revision(cid, trashed=True)})
        await db.ww_campaigns.update_one({"campaign_id": cid}, {"$set": {"status": "active", "updated_at": now_iso()}})
    return _meta_out(await _owned(cid, user))


@router.post("/campaigns/{cid}/archive")
async def archive(cid: str, user: dict = Depends(auth.get_current_user)):
    meta = await _owned(cid, user)
    if meta["status"] != "active":
        raise HTTPException(status_code=400, detail="Only an active campaign can be archived")
    await db.ww_campaigns.update_one({"campaign_id": cid}, {"$set": {"status": "archived", "updated_at": now_iso()}})
    return _meta_out(await _owned(cid, user))


@router.delete("/campaigns/{cid}")
async def delete_forever(cid: str, user: dict = Depends(auth.get_current_user)):
    meta = await _owned(cid, user)
    if meta["status"] != "trashed":
        raise HTTPException(status_code=400, detail="Move this campaign to Trash before deleting it forever")
    await db.ww_campaigns.update_one({"campaign_id": cid}, {"$set": {"status": "deleted", "updated_at": now_iso()}})
    await db.shares.update_many({"campaign_id": cid}, {"$set": {"active": False}})
    return {"ok": True}


# ---------------------------------------------------------------- AI presentation (never commits)
async def _result_doc(cid: str, rid: str) -> dict:
    d = await db.ww_results.find_one({"campaign_id": cid, "request_id": rid}, {"_id": 0})
    if not d:
        raise HTTPException(status_code=404, detail="No committed engine result with this request")
    return d


def _scene_text(view: dict) -> str:
    v = view or {}
    s = v.get("settlement") or {}
    scene = v.get("scene") or {}
    desc = (scene.get("description") or {}).get("value") if isinstance(scene.get("description"), dict) else scene.get("description")
    parts = [f"Character: {(v.get('character') or {}).get('name', 'the player')}",
             f"Place: {scene.get('title') or s.get('camp', {}).get('name') or s.get('location') or 'unknown'}",
             f"Situation: {desc or ''}"]
    return "\n".join(parts)


@router.post("/campaigns/{cid}/results/{rid}/narrate")
async def narrate(cid: str, rid: str, user: dict = Depends(auth.get_current_user)):
    await _owned(cid, user)
    d = await _result_doc(cid, rid)
    if d.get("narration"):
        return {"request_id": rid, "narration": d["narration"]}
    view = await host(f"playthrough/{cid}")
    text = await ai.narrate_result(_scene_text(view), d.get("declaration") or "", d["text"])
    if not text:
        raise HTTPException(status_code=502, detail="AI narration is unavailable right now. The engine result stands as recorded.")
    await db.ww_results.update_one({"campaign_id": cid, "request_id": rid}, {"$set": {"narration": text}})
    return {"request_id": rid, "narration": text}


@router.post("/campaigns/{cid}/suggest")
async def suggest(cid: str, user: dict = Depends(auth.get_current_user)):
    await _owned(cid, user, writable=True)
    view = await host(f"playthrough/{cid}")
    caps = [c for c in (view.get("intent_control") or {}).get("capabilities", []) if c.get("operation_id") != "record_player_action"]
    if not caps:
        raise HTTPException(status_code=400, detail="The engine lists no actions to suggest from right now")
    recent = [r["text"] for r in await db.ww_results.find({"campaign_id": cid}, {"_id": 0, "text": 1}).sort("created_at", -1).to_list(3)]
    pick = await ai.suggest_listed(_scene_text(view), [(c["capability_id"], c["title"]) for c in caps], recent)
    cap = next((c for c in caps if c["capability_id"] == pick.get("capability_id")), None)
    if not cap:
        raise HTTPException(status_code=502, detail="AI could not suggest a listed action. Choose one yourself.")
    return {"capability_id": cap["capability_id"], "title": cap["title"], "intention": cap.get("authored_intention") or "",
            "reason": pick.get("reason", ""), "view_token": view["intent_control"]["view_token"]}


async def _store_image(user_id: str, kind: str, data: bytes, ext="png") -> str:
    from server import _to_jpeg
    if ext == "png":
        data, ext = await asyncio.to_thread(_to_jpeg, data), "jpg"
    path = f"{APP_NAME}/{kind}/{user_id}/{new_id('img')}.{ext}"
    await asyncio.to_thread(put_object, path, data, MIME_TYPES.get(ext, "image/png"))
    await db.files.insert_one({"path": path, "user_id": user_id, "kind": kind,
                               "content_type": MIME_TYPES.get(ext, "image/png"), "created_at": now_iso()})
    return path


ART = {"manuscript": "late-medieval illuminated manuscript painting, muted earth pigments",
       "settlement": "painterly frontier landscape, soft morning light, oil painting"}


@router.post("/campaigns/{cid}/results/{rid}/paint")
async def paint(cid: str, rid: str, user: dict = Depends(auth.get_current_user)):
    meta = await _owned(cid, user)
    d = await _result_doc(cid, rid)
    if d.get("image_path"):
        return {"request_id": rid, "image_url": _file_url(d["image_path"])}
    prompt = f"{ART.get(meta.get('theme'), 'painterly illustration')}. Illustrate this moment, no text or lettering: {d['text'][:900]}"
    try:
        path = await _store_image(user["user_id"], "scene", await ai.generate_image(prompt))
    except Exception as e:
        logger.error(f"paint failed: {e}")
        raise HTTPException(status_code=502, detail="The painter is unavailable right now")
    await db.ww_results.update_one({"campaign_id": cid, "request_id": rid}, {"$set": {"image_path": path}})
    return {"request_id": rid, "image_url": _file_url(path)}


class PortraitIn(BaseModel):
    details: str = ""


@router.post("/campaigns/{cid}/portrait/generate")
async def portrait_generate(cid: str, body: PortraitIn, user: dict = Depends(auth.get_current_user)):
    meta = await _owned(cid, user)
    who = meta.get("character_name") or "the founder"
    prompt = f"{ART.get(meta.get('theme'), 'painterly')} portrait of {who}, head and shoulders. {body.details[:400]} No text."
    try:
        path = await _store_image(user["user_id"], "portrait", await ai.generate_image(prompt))
    except Exception as e:
        logger.error(f"portrait failed: {e}")
        raise HTTPException(status_code=502, detail="The painter is unavailable right now")
    await db.ww_campaigns.update_one({"campaign_id": cid}, {"$set": {"portrait_path": path}})
    return {"portrait_url": _file_url(path)}


@router.post("/campaigns/{cid}/portrait")
async def portrait_upload(cid: str, file: UploadFile = File(...), user: dict = Depends(auth.get_current_user)):
    await _owned(cid, user)
    data = await file.read(8 * 1024 * 1024 + 1)
    ext = (file.filename or "").rsplit(".", 1)[-1].lower()
    if len(data) > 8 * 1024 * 1024 or ext not in ("png", "jpg", "jpeg", "webp"):
        raise HTTPException(status_code=400, detail="Upload a PNG, JPG or WEBP image under 8 MB")
    path = await _store_image(user["user_id"], "portrait", data, "png" if ext == "png" else ext)
    await db.ww_campaigns.update_one({"campaign_id": cid}, {"$set": {"portrait_path": path}})
    return {"portrait_url": _file_url(path)}


# ---------------------------------------------------------------- animated moments (narrator plan, daily cap)
VIDEO_DAILY_CAP = 3


async def _video_allowed(user: dict) -> bool:
    if user.get("role") == "admin":
        return True
    from server import _has_premium_voice
    return await _has_premium_voice(user)


class AnimateIn(BaseModel):
    style: str = "painted"


async def _run_video(job_id: str, user_id: str, cid: str, rid: str, image_path: str, text: str, style: str):
    import base64
    from db import get_object
    import fal_video
    try:
        data, ctype = await asyncio.to_thread(get_object, image_path)
        data_url = f"data:{ctype or 'image/jpeg'};base64,{base64.b64encode(data).decode()}"
        mp4 = await asyncio.to_thread(fal_video.animate_image, data_url, text, style)
        path = f"{APP_NAME}/video/{user_id}/{new_id('vid')}.mp4"
        await asyncio.to_thread(put_object, path, mp4, "video/mp4")
        await db.files.insert_one({"path": path, "user_id": user_id, "kind": "video", "content_type": "video/mp4", "created_at": now_iso()})
        await db.ww_results.update_one({"campaign_id": cid, "request_id": rid}, {"$set": {"video_path": path}})
        await db.video_jobs.update_one({"job_id": job_id}, {"$set": {"status": "done", "video_path": path, "finished_at": now_iso()}})
    except Exception as e:
        credit = type(e).__name__ == "InsufficientCreditsError"
        logger.error(f"video job {job_id} failed: {type(e).__name__}: {str(e)[:200]}")
        await db.video_jobs.update_one({"job_id": job_id}, {"$set": {
            "status": "failed", "finished_at": now_iso(),
            "error": "The app's AI balance is too low for video right now." if credit else "The clip could not be made. Try again later."}})


@router.post("/campaigns/{cid}/results/{rid}/animate")
async def animate(cid: str, rid: str, body: AnimateIn, user: dict = Depends(auth.get_current_user)):
    from datetime import datetime, timezone
    await _owned(cid, user)
    if body.style not in ("painted", "cinematic"):
        raise HTTPException(status_code=400, detail="Choose painted or cinematic")
    if not await _video_allowed(user):
        raise HTTPException(status_code=403, detail="Animated moments are part of the Narrator Plan")
    d = await _result_doc(cid, rid)
    if not d.get("image_path"):
        raise HTTPException(status_code=400, detail="Paint this moment first; the clip animates the painting")
    if d.get("video_path"):
        return {"status": "done", "video_url": _file_url(d["video_path"])}
    running = await db.video_jobs.find_one({"campaign_id": cid, "request_id": rid, "status": "running"}, {"_id": 0})
    if running:
        return {"job_id": running["job_id"], "status": "running"}
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    used = await db.video_jobs.count_documents({"user_id": user["user_id"], "day": today, "status": {"$ne": "failed"}})
    if user.get("role") != "admin" and used >= VIDEO_DAILY_CAP:
        raise HTTPException(status_code=429, detail=f"You have used today's {VIDEO_DAILY_CAP} clips. More tomorrow.")
    job = {"job_id": new_id("vjob"), "user_id": user["user_id"], "campaign_id": cid, "request_id": rid, "style": body.style,
           "status": "running", "day": today, "created_at": now_iso()}
    await db.video_jobs.insert_one(job)
    asyncio.create_task(_run_video(job["job_id"], user["user_id"], cid, rid, d["image_path"], d["text"], body.style))
    return {"job_id": job["job_id"], "status": "running", "remaining_today": max(0, VIDEO_DAILY_CAP - used - 1)}


@router.get("/video-jobs/{job_id}")
async def video_job(job_id: str, user: dict = Depends(auth.get_current_user)):
    j = await db.video_jobs.find_one({"job_id": job_id, "user_id": user["user_id"]}, {"_id": 0})
    if not j:
        raise HTTPException(status_code=404, detail="Not found")
    return {"job_id": job_id, "status": j["status"], "error": j.get("error"), "video_url": _file_url(j.get("video_path"))}


# ---------------------------------------------------------------- storybook (engine-committed results only)
async def build_storybook(cid: str) -> Optional[dict]:
    meta = await db.ww_campaigns.find_one({"campaign_id": cid, "status": {"$nin": ["deleted", "trashed"]}}, {"_id": 0})
    if not meta:
        return None
    docs = await db.ww_results.find({"campaign_id": cid}, {"_id": 0}).sort("created_at", 1).to_list(2000)
    entries = [{"id": d["request_id"], "kind": d.get("family"), "declaration": d.get("declaration"), "text": d["text"],
                "narration": d.get("narration"), "image_url": _file_url(d.get("image_path")),
                "video_url": _file_url(d.get("video_path"))} for d in docs]
    chapters = [{"title": f"Chapter {i // 8 + 1}", "entries": entries[i:i + 8]} for i in range(0, len(entries), 8)]
    first_video = next((e["video_url"] for e in entries if e.get("video_url")), None)
    return {"title": meta["name"], "campaign_title": meta.get("entry_title"), "theme": meta.get("theme"),
            "cover_image": meta.get("cover_image"), "cover_video": first_video, "portrait_url": _file_url(meta.get("portrait_path")),
            "character": {"name": meta.get("character_name") or "A traveller"}, "turns": len(entries), "chapters": chapters}


public = APIRouter(prefix="/api")


async def _shared_book(share: dict) -> Optional[dict]:
    live = await build_storybook(share["campaign_id"])
    return (share.get("snapshot") or live) if live else None


@public.get("/public/stories/{share_id}")
async def public_story(share_id: str):
    share = await db.shares.find_one({"share_id": share_id, "active": True, "campaign_id": {"$exists": True}}, {"_id": 0})
    book = await _shared_book(share) if share else None
    if not book:
        raise HTTPException(status_code=404, detail="This storybook is no longer shared")
    return {**book, "mode": share["mode"], "shared_at": share["created_at"]}


@public.api_route("/s/{share_id}", methods=["GET", "HEAD"])
async def share_card(share_id: str, request: Request):
    from html import escape
    from fastapi.responses import Response as RawResponse
    share = await db.shares.find_one({"share_id": share_id, "active": True, "campaign_id": {"$exists": True}}, {"_id": 0})
    book = await _shared_book(share) if share else None
    host_name = request.headers.get("x-forwarded-host") or request.headers.get("host", "")
    origin = f"{request.headers.get('x-forwarded-proto', 'https')}://{host_name}"
    target = f"{origin}/story/{share_id}"
    if book:
        title = f"{book['title']} · the story of {book['character']['name']}"
        desc = f"{book['campaign_title']}. A WorldWard storybook of {book['turns']} engine-recorded turns."
        image = book.get("cover_image") or ""
        video = f"{origin}{book['cover_video']}" if book.get("cover_video") else ""
    else:
        title, desc, image, video = "WorldWard storybook", "This storybook is no longer shared.", "", ""
    t, d, i, u = (escape(x, quote=True) for x in (title, desc, image, target))
    html = (f'<!doctype html><html><head><meta charset="utf-8"><title>{t}</title><meta name="description" content="{d}">'
            f'<meta property="og:type" content="article"><meta property="og:site_name" content="WorldWard">'
            f'<meta property="og:title" content="{t}"><meta property="og:description" content="{d}"><meta property="og:url" content="{u}">'
            f'<meta property="og:image" content="{i}"><meta name="twitter:card" content="summary_large_image">'
            + (f'<meta property="og:video" content="{escape(video, quote=True)}"><meta property="og:video:type" content="video/mp4">' if video else "") +
            f'<meta http-equiv="refresh" content="0;url={u}"></head><body><a href="{u}">{t}</a></body></html>')
    return RawResponse(content=html, media_type="text/html")


class ShareIn(BaseModel):
    mode: str = "live"


@router.post("/campaigns/{cid}/shares")
async def create_share(cid: str, body: ShareIn, user: dict = Depends(auth.get_current_user)):
    import secrets
    if body.mode not in ("snapshot", "live"):
        raise HTTPException(status_code=400, detail="mode must be snapshot or live")
    await _owned(cid, user)
    share = {"share_id": secrets.token_urlsafe(9), "campaign_id": cid, "user_id": user["user_id"], "mode": body.mode,
             "active": True, "created_at": now_iso()}
    if body.mode == "snapshot":
        share["snapshot"] = await build_storybook(cid)
    await db.shares.insert_one(share)
    return {k: share[k] for k in ("share_id", "campaign_id", "mode", "active", "created_at")}


@router.get("/campaigns/{cid}/shares")
async def list_shares(cid: str, user: dict = Depends(auth.get_current_user)):
    await _owned(cid, user)
    return await db.shares.find({"campaign_id": cid, "user_id": user["user_id"], "active": True},
                                {"_id": 0, "snapshot": 0, "user_id": 0}).sort("created_at", -1).to_list(100)
