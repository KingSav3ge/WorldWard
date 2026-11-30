import io
import os
import asyncio
import logging
from datetime import datetime, timezone, timedelta
from typing import Optional, List

from fastapi import FastAPI, APIRouter, HTTPException, Request, Response, UploadFile, File, Depends
from fastapi.responses import Response as RawResponse, JSONResponse
from starlette.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from db import db, client, now_iso, new_id, init_storage, get_object
from billing_rules import plan_active, plan_expiry
import auth
import ai_services as ai
import worldward
import payments
import commerce
from seed_data import SCENARIOS, STORE_ITEMS, PAYMENT_PROVIDERS, CATALOGUE_V05, CATALOGUE_TO_SCENARIO, catalogue_theme

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s")
logger = logging.getLogger("irgs.server")

app = FastAPI(title="IRGS")
api = APIRouter(prefix="/api")

SCENARIO_MAP = {s["id"]: s for s in SCENARIOS}
STORE_MAP = {i["id"]: i for i in STORE_ITEMS}


# ---------------------------------------------------------------- models
class RegisterIn(BaseModel):
    email: str
    password: str
    name: Optional[str] = None


class LoginIn(BaseModel):
    email: str
    password: str


class GoogleSessionIn(BaseModel):
    session_id: str


class ConceptVisibilityIn(BaseModel):
    show_to_players: bool


class TTSIn(BaseModel):
    text: str
    voice: Optional[str] = None
    engine: str = "openai"


class CheckoutIn(BaseModel):
    item_id: str
    provider: str


# ---------------------------------------------------------------- helpers
def _set_cookie(response: Response, name: str, value: str):
    response.set_cookie(name, value, httponly=True, secure=True, samesite="lax",
                        max_age=7 * 24 * 3600, path="/")


async def _entitlements(user_id: str) -> List[dict]:
    docs = await db.entitlements.find({"user_id": user_id}, {"_id": 0}).to_list(500)
    now = datetime.now(timezone.utc)
    out = []
    for d in docs:
        end = plan_expiry(d)  # includes gift days banked after a paid Stripe period
        d["active"] = plan_active(d, now)
        d["effective_expires_at"] = end.isoformat() if end else None
        out.append(d)
    return out


async def _owns_scenario(user: dict, scenario: dict) -> bool:
    if not scenario.get("premium") or user.get("role") == "admin":
        return True
    ents = await _entitlements(user["user_id"])
    return any(e["active"] and e.get("scenario_id") == scenario["id"] for e in ents)


async def _has_premium_voice(user: dict) -> bool:
    if user.get("role") == "admin":
        return True
    ents = await _entitlements(user["user_id"])
    return any(e["active"] and e["item_id"] == "sub-elevenlabs-narration" for e in ents)


def _file_url(path: Optional[str]) -> Optional[str]:
    return f"/api/files/{path}" if path else None


def _to_jpeg(data: bytes) -> bytes:
    from PIL import Image
    img = Image.open(io.BytesIO(data)).convert("RGB")
    img.thumbnail((1280, 1280))
    buf = io.BytesIO()
    img.save(buf, "JPEG", quality=84, optimize=True)
    return buf.getvalue()


# ---------------------------------------------------------------- auth
@api.get("/")
async def root():
    return {"app": "IRGS", "version": "3.3.E", "line": "Emergent continuation of Core 3.3 (website & app)", "engine_reference": "3.3.C (Codex engine line)", "status": "ok"}


@api.post("/auth/register")
async def register(body: RegisterIn, response: Response):
    user, token = await auth.register_user(body.email, body.password, body.name)
    _set_cookie(response, "access_token", token)
    return {"user": user, "token": token}


@api.post("/auth/login")
async def login(body: LoginIn, response: Response):
    user, token = await auth.login_user(body.email, body.password)
    _set_cookie(response, "access_token", token)
    return {"user": user, "token": token}


@api.post("/auth/google/session")
async def google_session(body: GoogleSessionIn, response: Response):
    user, token = await auth.process_google_session(body.session_id)
    _set_cookie(response, "session_token", token)
    return {"user": user, "token": token}


@api.get("/auth/me")
async def me(user: dict = Depends(auth.get_current_user)):
    return user


@api.post("/auth/logout")
async def logout(request: Request, response: Response):
    token = request.cookies.get("session_token")
    if token:
        await db.user_sessions.delete_one({"session_token": token})
    response.delete_cookie("access_token", path="/", secure=True, samesite="lax")
    response.delete_cookie("session_token", path="/", secure=True, samesite="lax")
    return {"ok": True}


# ---------------------------------------------------------------- content
@api.get("/catalogue")
async def catalogue(user: dict = Depends(auth.get_current_user)):
    """Content Library v0.5 (IRGS-Catalog). Players see playable records only; admins also see unreleased concepts."""
    is_admin = user.get("role") == "admin"
    show = await _concepts_visible()
    wished = {w["concept_id"] async for w in db.wishlists.find({"user_id": user["user_id"]}, {"_id": 0, "concept_id": 1})}
    counts = {}
    if is_admin:
        async for row in db.wishlists.aggregate([{"$group": {"_id": "$concept_id", "n": {"$sum": 1}}}]):
            counts[row["_id"]] = row["n"]
    out = []
    for r in CATALOGUE_V05["records"]:
        sid = CATALOGUE_TO_SCENARIO.get(r["catalogue_id"])
        if not sid and not is_admin and not show:
            continue
        p = r["public"]
        out.append({"id": r["catalogue_id"], "tier": r["tier"], "title": r["title"], "tagline": r.get("tagline"),
                    "genres": p.get("genres", []), "setting": p.get("setting_label"), "period": p.get("period_label"),
                    "synopsis": p.get("synopsis"), "status": r["catalogue_status"], "launch": r["placement"].get("release_wave"),
                    "playable": bool(sid), "scenario_id": sid, "theme": catalogue_theme(p.get("genres", []), p.get("setting_label") or ""),
                    "wishlisted": r["catalogue_id"] in wished, **({"wishlist_count": counts.get(r["catalogue_id"], 0)} if is_admin else {})})
    return {"version": CATALOGUE_V05["catalogue_version"], "counts": CATALOGUE_V05["counts"], "records": out,
            "concepts_visible": show}


async def _concepts_visible() -> bool:
    doc = await db.app_settings.find_one({"key": "concepts_visible"}, {"_id": 0})
    return bool(doc and doc.get("value"))


@api.put("/admin/catalogue/visibility")
async def set_concept_visibility(body: ConceptVisibilityIn, user: dict = Depends(auth.get_current_user)):
    if user.get("role") != "admin":
        raise HTTPException(status_code=403, detail="Admins only")
    await db.app_settings.update_one({"key": "concepts_visible"}, {"$set": {"value": body.show_to_players}}, upsert=True)
    return {"concepts_visible": body.show_to_players}


async def _wishable(concept_id: str, user: dict):
    rec = next((r for r in CATALOGUE_V05["records"] if r["catalogue_id"] == concept_id), None)
    if not rec:
        raise HTTPException(status_code=404, detail="Concept not found")
    if CATALOGUE_TO_SCENARIO.get(concept_id):
        raise HTTPException(status_code=400, detail="This campaign is already playable")
    if user.get("role") != "admin" and not await _concepts_visible():
        raise HTTPException(status_code=404, detail="Concept not found")


@api.post("/catalogue/{concept_id}/wishlist")
async def add_wishlist(concept_id: str, user: dict = Depends(auth.get_current_user)):
    await _wishable(concept_id, user)
    await db.wishlists.update_one({"user_id": user["user_id"], "concept_id": concept_id},
                                  {"$setOnInsert": {"created_at": now_iso()}}, upsert=True)
    return {"concept_id": concept_id, "wishlisted": True}


@api.delete("/catalogue/{concept_id}/wishlist")
async def remove_wishlist(concept_id: str, user: dict = Depends(auth.get_current_user)):
    await db.wishlists.delete_one({"user_id": user["user_id"], "concept_id": concept_id})
    return {"concept_id": concept_id, "wishlisted": False}


@api.get("/ai/providers")
async def providers():
    return {"providers": ai.PROVIDERS, "default_provider": ai.DEFAULT_PROVIDER, "default_model": ai.DEFAULT_MODEL}


@api.get("/files/{path:path}")
async def serve_file(path: str):
    rec = await db.files.find_one({"path": path, "is_deleted": {"$ne": True}}, {"_id": 0})
    if not rec:
        raise HTTPException(status_code=404, detail="File not found")
    data, ctype = await asyncio.to_thread(get_object, path)
    return RawResponse(content=data, media_type=rec.get("content_type", ctype),
                       headers={"Cache-Control": "public, max-age=86400"})


@api.delete("/shares/{share_id}")
async def revoke_share(share_id: str, user: dict = Depends(auth.get_current_user)):
    res = await db.shares.update_one({"share_id": share_id, "user_id": user["user_id"]}, {"$set": {"active": False}})
    if not res.matched_count:
        raise HTTPException(status_code=404, detail="Share link not found")
    return {"ok": True}


# ---------------------------------------------------------------- voice
@api.get("/voice/options")
async def voice_options(user: dict = Depends(auth.get_current_user)):
    return {
        "openai": ai.TTS_VOICES,
        "elevenlabs": ai.ELEVEN_VOICES,
        "premium_active": await _has_premium_voice(user),
        "elevenlabs_configured": bool(os.environ.get("ELEVENLABS_API_KEY")),
    }


@api.post("/voice/tts")
async def tts(body: TTSIn, user: dict = Depends(auth.get_current_user)):
    if not body.text.strip():
        raise HTTPException(status_code=400, detail="Nothing to read aloud")
    if body.engine not in ("openai", "elevenlabs"):
        raise HTTPException(status_code=400, detail="Unknown voice engine")
    mocked = False
    voice = body.voice or "fable"
    downgraded = False
    if body.engine == "elevenlabs" and not await _has_premium_voice(user):
        body.engine, voice, downgraded = "openai", "fable", True
    if body.engine == "elevenlabs":
        el = next((v for v in ai.ELEVEN_VOICES if v["id"] == voice), ai.ELEVEN_VOICES[0])
        voice = el["fallback"]
        mocked = True
    try:
        audio = await ai.tts_speak(body.text, voice)
    except Exception as e:
        logger.error(f"tts failed: {e}")
        raise HTTPException(status_code=502, detail="Narration voice is unavailable right now")
    return {"audio_base64": audio, "format": "mp3", "engine": body.engine, "mocked": mocked, "downgraded": downgraded}


@api.post("/voice/stt")
async def stt(file: UploadFile = File(...), user: dict = Depends(auth.get_current_user)):
    data = await file.read(25 * 1024 * 1024 + 1)
    if not data:
        raise HTTPException(status_code=400, detail="Empty recording")
    if len(data) > 25 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="Recording too large (max 25MB)")
    try:
        text = await ai.stt_transcribe(data, file.filename or "audio.webm")
    except Exception as e:
        logger.error(f"stt failed: {e}")
        raise HTTPException(status_code=422, detail="Could not transcribe that recording, please try again")
    return {"text": text}


# ---------------------------------------------------------------- store (MOCKED checkout)
@api.get("/store/items")
async def store_items(user: dict = Depends(auth.get_current_user)):
    ents = await _entitlements(user["user_id"])
    owned = {e["item_id"] for e in ents if e["active"]}
    return {"items": [{**i, "owned": i["id"] in owned} for i in STORE_ITEMS], "providers": PAYMENT_PROVIDERS}


@api.post("/store/checkout")
async def checkout(body: CheckoutIn, user: dict = Depends(auth.get_current_user)):
    item = STORE_MAP.get(body.item_id)
    prov = next((p for p in PAYMENT_PROVIDERS if p["id"] == body.provider), None)
    if not item or not prov:
        raise HTTPException(status_code=400, detail="Unknown item or payment provider")
    ents = await _entitlements(user["user_id"])
    if any(e["active"] and e["item_id"] == item["id"] for e in ents):
        raise HTTPException(status_code=400, detail="You already own this")
    amount = round(item["price"] * prov.get("rate", 1), 2)
    order = {
        "order_id": new_id("order"), "user_id": user["user_id"], "item_id": item["id"], "title": item["title"],
        "provider": prov["id"], "currency": prov["currency"], "amount": amount, "status": "paid",
        "mocked": True, "created_at": now_iso(),
    }
    await db.orders.insert_one(order)
    expires = (datetime.now(timezone.utc) + timedelta(days=30)).isoformat() if item["kind"] == "subscription" else None
    await db.entitlements.update_one(
        {"user_id": user["user_id"], "item_id": item["id"]},
        {"$set": {"kind": item["kind"], "scenario_id": item.get("scenario_id"), "title": item["title"],
                  "order_id": order["order_id"], "granted_at": now_iso(), "expires_at": expires,
                  "cancelled": False}},
        upsert=True,
    )
    order.pop("_id", None)
    return {"order": order}


@api.get("/store/orders")
async def orders(user: dict = Depends(auth.get_current_user)):
    return await db.orders.find({"user_id": user["user_id"]}, {"_id": 0}).sort("created_at", -1).to_list(200)


@api.get("/store/entitlements")
async def entitlements(user: dict = Depends(auth.get_current_user)):
    return await _entitlements(user["user_id"])


@api.post("/store/subscriptions/{item_id}/cancel")
async def cancel_subscription(item_id: str, user: dict = Depends(auth.get_current_user)):
    res = await db.entitlements.update_one({"user_id": user["user_id"], "item_id": item_id, "kind": "subscription"},
                                           {"$set": {"cancelled": True}})
    if not res.matched_count:
        raise HTTPException(status_code=404, detail="Subscription not found")
    return {"ok": True}


# ---------------------------------------------------------------- app wiring
app.include_router(api)
app.include_router(worldward.router)
app.include_router(worldward.public)
app.include_router(payments.router)
app.include_router(commerce.router)
_cors_origins = [o.strip() for o in os.environ.get("CORS_ORIGINS", "").split(",") if o.strip() and o.strip() != "*"]
if _cors_origins:
    # the app is served same-origin; cross-origin access exists only for an explicit allowlist
    app.add_middleware(CORSMiddleware, allow_credentials=True, allow_origins=_cors_origins,
                       allow_methods=["*"], allow_headers=["*"])


@app.middleware("http")
async def csrf_origin_guard(request: Request, call_next):
    """Block cross-site state-changing requests that ride on the auth cookie (CSRF)."""
    if request.method not in ("GET", "HEAD", "OPTIONS") and request.cookies and \
            not request.headers.get("authorization"):
        origin = request.headers.get("origin")
        if origin:
            host = request.headers.get("x-forwarded-host") or request.headers.get("host", "")
            if origin.split("://", 1)[-1] != host and origin not in _cors_origins:
                return JSONResponse(status_code=403, content={"detail": "Cross-site request blocked"})
    return await call_next(request)


@app.on_event("startup")
async def startup():
    await auth.seed_admin()
    await db.users.create_index("email", unique=True)
    await db.users.create_index("username", unique=True, sparse=True)
    await db.login_attempts.create_index("identifier")
    await db.ww_campaigns.create_index("campaign_id", unique=True)
    await db.ww_results.create_index([("campaign_id", 1), ("request_id", 1)], unique=True)
    asyncio.create_task(worldward.refresh_engine())
    await db.shares.create_index("share_id", unique=True)
    await db.payment_transactions.create_index("session_id", unique=True)
    await db.play_minutes.create_index([("user_id", 1), ("minute", 1)], unique=True)
    await db.gifts.create_index("gift_code", unique=True)
    await payments.reconcile_partial_refunds()
    await db.wishlists.create_index([("user_id", 1), ("concept_id", 1)], unique=True)
    try:
        await asyncio.to_thread(init_storage)
    except Exception as e:
        logger.error(f"object storage init failed: {e}")


@app.on_event("shutdown")
async def shutdown():
    client.close()
