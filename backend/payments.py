"""Stripe: one-off purchases, the Narrator Plan subscription, invoices/receipts, billing portal and creator payouts (Connect).

Uses the app owner's own Stripe account via STRIPE_API_KEY. Amounts are defined server-side only.
"""
import os
import asyncio
import logging
from datetime import datetime, timezone
from typing import Optional

import stripe
from dotenv import load_dotenv
from fastapi import APIRouter, BackgroundTasks, HTTPException, Depends, Request
from pydantic import BaseModel

load_dotenv()

from db import db, now_iso
from billing_rules import charge_refund_status, days_between, gift_days, plan_active, plan_expiry
import auth
import emails
from seed_data import STORE_ITEMS

logger = logging.getLogger("irgs.payments")
router = APIRouter(prefix="/api")
STORE_MAP = {i["id"]: i for i in STORE_ITEMS}
CREATOR_SHARE = 0.80
TAX_CODES = {"campaign": "txcd_10302000", "cosmetic": "txcd_10302000", "subscription": "txcd_10103001"}

stripe.api_key = os.environ["STRIPE_API_KEY"]
# A publishable key cannot run server calls; fall back to the shared test key so checkout keeps working.
KEY_PROBLEM = "publishable" if stripe.api_key.startswith("pk_") else None
if KEY_PROBLEM:
    logger.warning("STRIPE_API_KEY is a publishable key; using the shared test key until a secret key is saved")
    stripe.api_key = "sk_test_emergent"
SHARED_TEST_KEY = stripe.api_key.startswith("sk_test_emergent")
CLIENT = stripe.StripeClient(stripe.api_key)
MODE = "live" if "_live_" in stripe.api_key else "test"
V2_INCLUDE = ["configuration.recipient", "requirements"]
if SHARED_TEST_KEY:
    # The platform's shared test key only supports Checkout, through the Emergent proxy.
    stripe.api_base = "https://integrations.emergentagent.com/stripe"


async def _s(fn, *args, **kwargs):
    return await asyncio.to_thread(fn, *args, **kwargs)


def _full_account() -> bool:
    return not SHARED_TEST_KEY


async def _tax_enabled() -> bool:
    doc = await db.app_settings.find_one({"key": "stripe_tax"}, {"_id": 0})
    return _full_account() and bool(doc and doc.get("value"))


class CheckoutIn(BaseModel):
    item_id: str
    origin_url: str
    gift: bool = False
    months: int = 1
    recipient_name: str = ""
    message: str = ""


GIFT_MONTHS = {1: 0, 2: 0, 4: 0, 6: 0.10, 9: 0.10, 12: 0.20}


def gift_price(item: dict, months: int) -> float:
    if item["kind"] != "subscription":
        return item["price"]
    return round(item["price"] * months * (1 - GIFT_MONTHS[months]), 2)


class OriginIn(BaseModel):
    origin_url: str


class OnboardIn(BaseModel):
    origin_url: str
    country: str = "ca"


class CreatorAssignIn(BaseModel):
    creator_user_id: Optional[str] = None


async def _customer(user: dict) -> Optional[str]:
    if not _full_account():
        return None
    doc = await db.stripe_customers.find_one({"user_id": user["user_id"], "mode": MODE}, {"_id": 0})
    if doc:
        return doc["customer_id"]
    c = await _s(stripe.Customer.create, email=user.get("email"), name=user.get("name"), metadata={"user_id": user["user_id"]})
    await db.stripe_customers.insert_one({"user_id": user["user_id"], "customer_id": c.id, "mode": MODE, "created_at": now_iso()})
    return c.id


async def _creator_account(item_id: str) -> Optional[str]:
    link = await db.item_creators.find_one({"item_id": item_id}, {"_id": 0})
    if not link:
        return None
    cr = await db.creators.find_one({"user_id": link["creator_user_id"], "mode": MODE}, {"_id": 0})
    return cr["account_id"] if cr and cr.get("charges_enabled") else None


@router.post("/payments/checkout")
async def create_checkout(body: CheckoutIn, user: dict = Depends(auth.get_current_user)):
    item = STORE_MAP.get(body.item_id)
    if not item:
        raise HTTPException(status_code=400, detail="Unknown item")
    if not body.origin_url.startswith("http"):
        raise HTTPException(status_code=400, detail="Invalid origin")
    if body.gift and item["kind"] == "subscription" and body.months not in GIFT_MONTHS:
        raise HTTPException(status_code=400, detail="Choose 1, 2, 4, 6, 9 or 12 months")
    if not body.gift:
        owned = await db.entitlements.find_one({"user_id": user["user_id"], "item_id": item["id"]}, {"_id": 0})
        if plan_active(owned):  # includes banked gift days
            raise HTTPException(status_code=400, detail="You already own this")
    months = body.months if body.gift and item["kind"] == "subscription" else None
    price = gift_price(item, months) if months else item["price"]
    cents = int(round(price * 100))
    sub = item["kind"] == "subscription" and not body.gift
    title = f"Gift: {item['title']}" + (f" · {months} month{'s' if months > 1 else ''}" if months else "") if body.gift else item["title"]
    price_data = {"currency": "usd", "unit_amount": cents,
                  "product_data": {"name": title, **({"tax_code": TAX_CODES[item["kind"]]} if _full_account() else {})}}
    if sub:
        price_data["recurring"] = {"interval": item.get("interval", "month")}
    if await _tax_enabled():
        price_data["tax_behavior"] = "exclusive"
    origin = body.origin_url.rstrip("/")
    kwargs = dict(
        mode="subscription" if sub else "payment",
        line_items=[{"price_data": price_data, "quantity": 1}],
        success_url=f"{origin}/payment/success?session_id={{CHECKOUT_SESSION_ID}}",
        cancel_url=f"{origin}/store?checkout=cancelled",
        metadata={"user_id": user["user_id"], "item_id": item["id"], "gift": "1" if body.gift else "",
                  "months": str(months or "")},
        client_reference_id=user["user_id"],
    )
    cust = await _customer(user)
    if cust:
        kwargs["customer"] = cust
    elif user.get("email"):
        kwargs["customer_email"] = user["email"]
    if sub:
        kwargs["subscription_data"] = {"metadata": {"user_id": user["user_id"], "item_id": item["id"]}}
    else:
        kwargs["invoice_creation"] = {"enabled": True, "invoice_data": {"metadata": {"item_id": item["id"]}}}
        dest = await _creator_account(item["id"]) if _full_account() else None
        if dest:
            kwargs["payment_intent_data"] = {"application_fee_amount": cents - int(round(cents * CREATOR_SHARE)),
                                             "transfer_data": {"destination": dest}, "metadata": {"item_id": item["id"]}}
    if await _tax_enabled():
        kwargs["automatic_tax"] = {"enabled": True}
        kwargs["billing_address_collection"] = "required"
        if cust:
            kwargs["customer_update"] = {"address": "auto", "name": "auto"}
    try:
        session = await _s(stripe.checkout.Session.create, **kwargs)
    except stripe.error.StripeError as e:
        logger.error(f"checkout create failed: {e}")
        raise HTTPException(status_code=502, detail=e.user_message or "Stripe could not start the checkout")
    await db.payment_transactions.insert_one({
        "session_id": session.id, "user_id": user["user_id"], "item_id": item["id"], "title": title,
        "amount": price, "gift": body.gift, "months": months,
        "gift_note": {"recipient_name": body.recipient_name.strip()[:60], "message": body.message.strip()[:300]} if body.gift else None, "currency": "usd", "mode": kwargs["mode"], "status": "initiated", "payment_status": "pending",
        "creator_account": (kwargs.get("payment_intent_data") or {}).get("transfer_data", {}).get("destination"),
        "created_at": now_iso(), "updated_at": now_iso()})
    return {"checkout_url": session.url, "session_id": session.id}


async def _fulfil(session) -> None:
    """Grant the entitlement once per paid session (shared by polling and webhook)."""
    s = session if isinstance(session, dict) else session.to_dict()
    res = await db.payment_transactions.find_one_and_update(
        {"session_id": s["id"], "payment_status": {"$ne": "paid"}},
        {"$set": {"status": "completed", "payment_status": "paid", "subscription_id": s.get("subscription"),
                  "payment_intent_id": s.get("payment_intent"), "invoice_id": s.get("invoice"),
                  "amount_total": (s.get("amount_total") or 0) / 100, "tax": ((s.get("total_details") or {}).get("amount_tax") or 0) / 100,
                  "customer_id": s.get("customer"), "updated_at": now_iso()}})
    if not res:
        return
    item = STORE_MAP.get(res["item_id"])
    if res.get("gift"):
        import secrets
        note = res.get("gift_note") or {}
        await db.gifts.update_one({"session_id": s["id"]}, {"$setOnInsert": {
            "gift_code": secrets.token_urlsafe(12), "session_id": s["id"], "buyer_id": res["user_id"], "item_id": item["id"],
            "title": item["title"], "months": res.get("months"), "recipient_name": note.get("recipient_name", ""),
            "message": note.get("message", ""), "status": "unclaimed", "created_at": now_iso()}}, upsert=True)
        await db.orders.insert_one({"order_id": s["id"], "user_id": res["user_id"], "item_id": item["id"], "title": res["title"],
                                    "provider": "stripe", "currency": "USD", "amount": (s.get("amount_total") or 0) / 100,
                                    "status": "paid", "mocked": False, "gift": True, "created_at": now_iso()})
        return
    expires = None
    if item["kind"] == "subscription" and s.get("subscription") and _full_account():
        subn = await _s(stripe.Subscription.retrieve, s["subscription"])
        end = subn.get("current_period_end") or subn["items"]["data"][0].get("current_period_end")
        expires = datetime.fromtimestamp(end, tz=timezone.utc).isoformat()
    elif item["kind"] == "subscription":
        expires = datetime.fromtimestamp(datetime.now(timezone.utc).timestamp() + 31 * 86400, tz=timezone.utc).isoformat()
    cur = await db.entitlements.find_one({"user_id": res["user_id"], "item_id": item["id"]}, {"_id": 0})
    # Banked gift days belong to this subscription; a new purchase starts after they were used.
    same_sub = bool(cur) and cur.get("subscription_id") == s.get("subscription")
    keep_days = 0
    if cur and not same_sub and item["kind"] == "subscription":
        # Unused gift time (a gift-only plan or banked gift days) carries over to the new subscription.
        now = datetime.now(timezone.utc)
        end = plan_expiry(cur)
        if end and end > now:
            paid_end = now if cur.get("provider") == "gift" else max(now, datetime.fromisoformat(cur["expires_at"]))
            keep_days = days_between(paid_end, end)
    await db.entitlements.update_one({"user_id": res["user_id"], "item_id": item["id"]}, {"$set": {
        "kind": item["kind"], "scenario_id": item.get("scenario_id"), "title": item["title"], "order_id": s["id"],
        "provider": "stripe", "subscription_id": s.get("subscription"), "granted_at": now_iso(), "expires_at": expires,
        "cancelled": False, "revoked": False, **({} if same_sub else {"gift_days": keep_days, "gift_codes": cur.get("gift_codes", []) if keep_days and cur else []})}}, upsert=True)
    await db.orders.insert_one({"order_id": s["id"], "user_id": res["user_id"], "item_id": item["id"], "title": item["title"],
                                "provider": "stripe", "currency": "USD", "amount": (s.get("amount_total") or 0) / 100,
                                "status": "paid", "mocked": False, "created_at": now_iso()})


@router.get("/payments/status/{session_id}")
async def payment_status(session_id: str):
    rec = await db.payment_transactions.find_one({"session_id": session_id}, {"_id": 0})
    if not rec:
        raise HTTPException(status_code=404, detail="Transaction not found")
    if rec["payment_status"] != "paid":
        try:
            s = await _s(stripe.checkout.Session.retrieve, session_id)
            if s.payment_status == "paid" or (s.status == "complete" and s.mode == "subscription"):
                await _fulfil(s)
            elif s.status == "expired":
                await db.payment_transactions.update_one({"session_id": session_id}, {"$set": {"status": "expired", "payment_status": "expired"}})
        except stripe.error.StripeError as e:
            logger.warning(f"status check failed: {e}")
        rec = await db.payment_transactions.find_one({"session_id": session_id}, {"_id": 0})
    gift = await db.gifts.find_one({"session_id": session_id}, {"_id": 0, "gift_code": 1}) if rec.get("gift") else None
    return {"session_id": session_id, "status": rec["status"], "payment_status": rec["payment_status"], "title": rec.get("title"),
            "gift_code": (gift or {}).get("gift_code")}


async def reconcile_partial_refunds() -> int:
    """Correct purchases an earlier webhook marked 'refunded' although only part was refunded."""
    fixed = 0
    async for t in db.payment_transactions.find({"payment_status": "refunded", "refunded_amount": {"$gt": 0}}, {"_id": 0}):
        price = t.get("amount_total") if t.get("amount_total") is not None else t.get("amount", 0)
        if price and t["refunded_amount"] < price:
            await db.payment_transactions.update_one({"session_id": t["session_id"], "payment_status": "refunded"},
                                                     {"$set": {"payment_status": "partially_refunded"}})
            fixed += 1
    if fixed:
        logger.info(f"Corrected {fixed} partially refunded purchase(s)")
    return fixed


async def end_access(session_id: str) -> bool:
    """End what a refunded purchase granted, exactly once (admin refund or Stripe Dashboard refund)."""
    t = await db.payment_transactions.find_one_and_update({"session_id": session_id, "access_ended": {"$ne": True}},
                                                          {"$set": {"access_ended": True, "access_ended_at": now_iso()}})
    if not t:
        return False
    if t.get("subscription_id") and _full_account():
        try:
            await _s(stripe.Subscription.cancel, t["subscription_id"])
        except stripe.error.StripeError as e:
            logger.warning(f"subscription cancel failed: {e}")
    gift = await db.gifts.find_one({"session_id": session_id}, {"_id": 0})
    holder = (gift or {}).get("claimed_by") if gift else t["user_id"]
    if gift:
        await db.gifts.update_one({"session_id": session_id}, {"$set": {"status": "refunded"}})
    if holder:
        key = {"user_id": holder, "item_id": t["item_id"]}
        ent = await db.entitlements.find_one(key, {"_id": 0})
        if gift and gift["gift_code"] in ((ent or {}).get("gift_codes") or []):
            # A banked gift: remove only its days, never the recipient's own paid plan.
            days = min(gift_days(gift.get("months") or 0), float(ent.get("gift_days") or 0))
            await db.entitlements.update_one(key, {"$inc": {"gift_days": -days}, "$pull": {"gift_codes": gift["gift_code"]}})
            await db.entitlements.update_one({**key, "gift_days": {"$lt": 1e-6}}, {"$set": {"gift_days": 0}})
        elif ent and (gift or ent.get("order_id") == session_id
                      or (t.get("subscription_id") and ent.get("subscription_id") == t["subscription_id"])):
            await db.entitlements.update_one(key, {"$set": {"expires_at": now_iso(), "revoked": True, "cancelled": True}})
    return True


def _subscription_of_payment(pi: str) -> Optional[str]:
    """Subscription charges carry no session payment intent; find the subscription through its invoice."""
    pays = stripe.InvoicePayment.list(payment={"type": "payment_intent", "payment_intent": pi}, limit=1).data
    if not pays:
        return None
    inv = stripe.Invoice.retrieve(pays[0].invoice)
    parent = (inv.get("parent") or {}).get("subscription_details") or {}
    return parent.get("subscription") or inv.get("subscription")


async def _refunded_tx(pi: Optional[str]) -> Optional[dict]:
    if not pi:
        return None
    tx = await db.payment_transactions.find_one({"$or": [{"payment_intent_id": pi}, {"refund_payment_intent": pi}]}, {"_id": 0, "session_id": 1})
    if tx or not _full_account():
        return tx
    try:
        sub = await _s(_subscription_of_payment, pi)
    except stripe.error.StripeError as e:
        logger.warning(f"refund lookup failed: {e}")
        return None
    if not sub:
        return None
    return await db.payment_transactions.find_one({"subscription_id": sub}, {"_id": 0, "session_id": 1}, sort=[("created_at", -1)])


async def _webhook_secret() -> str:
    doc = await db.app_settings.find_one({"key": "stripe_webhook_secret"}, {"_id": 0})
    return os.environ.get("STRIPE_WEBHOOK_SECRET") or (doc or {}).get("value", "")


@router.post("/webhook/stripe")
async def stripe_webhook(request: Request, tasks: BackgroundTasks):
    payload, sig = await request.body(), request.headers.get("stripe-signature", "")
    secret = await _webhook_secret()
    if not secret:
        raise HTTPException(status_code=503, detail="Webhook not configured")
    try:
        event = stripe.Webhook.construct_event(payload, sig, secret)
    except (ValueError, stripe.error.SignatureVerificationError):
        raise HTTPException(status_code=400, detail="Invalid signature")
    obj, t = event["data"]["object"], event["type"]
    if t in ("checkout.session.completed", "checkout.session.async_payment_succeeded") and \
            (obj.get("payment_status") == "paid" or obj.get("mode") == "subscription"):
        await _fulfil(obj)
    elif t in ("customer.subscription.updated", "customer.subscription.deleted"):
        md = obj.get("metadata") or {}
        end = obj.get("current_period_end") or ((obj.get("items") or {}).get("data") or [{}])[0].get("current_period_end")
        upd = {"cancelled": bool(obj.get("cancel_at_period_end")) or t.endswith("deleted")}
        if t.endswith("deleted"):
            upd["expires_at"] = now_iso()
        elif end:
            upd["expires_at"] = datetime.fromtimestamp(end, tz=timezone.utc).isoformat()
        await db.entitlements.update_one({"user_id": md.get("user_id"), "item_id": md.get("item_id")}, {"$set": upd})
    elif t == "account.updated":
        await db.creators.update_one({"account_id": obj["id"]}, {"$set": {
            "charges_enabled": obj.get("charges_enabled"), "payouts_enabled": obj.get("payouts_enabled"),
            "details_submitted": obj.get("details_submitted"), "updated_at": now_iso()}})
    elif t == "charge.refunded":
        # A partial refund must stay partial: compare what Stripe refunded with the charge.
        status, refunded = charge_refund_status(obj.get("amount") or 0, obj.get("amount_refunded") or 0, obj.get("refunded"))
        tx = await _refunded_tx(obj.get("payment_intent"))
        if tx:
            await db.payment_transactions.update_one({"session_id": tx["session_id"]}, {"$set": {
                "status": status, "payment_status": status, "refunded_amount": refunded, "refund_payment_intent": obj.get("payment_intent")}})
            await db.orders.update_one({"order_id": tx["session_id"]}, {"$set": {"status": status, "refunded_amount": refunded}})
            # Any refund, including one made in the Stripe Dashboard, ends access (once).
            await end_access(tx["session_id"])
            tasks.add_task(emails.send_refund_receipts, tx["session_id"])
    return {"received": True}


# ---------------------------------------------------------------- billing page
def _list_invoices(customer_id: str) -> list:
    out = []
    for inv in stripe.Invoice.list(customer=customer_id, limit=20).auto_paging_iter():
        out.append({"id": inv.id, "number": inv.number, "status": inv.status, "total": (inv.total or 0) / 100,
                    "currency": inv.currency, "created": inv.created, "url": inv.hosted_invoice_url, "pdf": inv.invoice_pdf})
        if len(out) >= 20:
            break
    return out


def _ensure_portal_config():
    if stripe.billing_portal.Configuration.list(limit=1, is_default=True).data:
        return
    stripe.billing_portal.Configuration.create(
        business_profile={"headline": "WorldWard billing"},
        features={"invoice_history": {"enabled": True}, "payment_method_update": {"enabled": True},
                  "customer_update": {"enabled": True, "allowed_updates": ["email", "address", "name"]},
                  "subscription_cancel": {"enabled": True, "mode": "at_period_end"}})


def _register_webhook(url: str, events: list):
    for ep in stripe.WebhookEndpoint.list(limit=100).auto_paging_iter():
        if ep.url == url:
            stripe.WebhookEndpoint.delete(ep.id)
    return stripe.WebhookEndpoint.create(url=url, enabled_events=events, connect=False)


@router.get("/billing/summary")
async def billing_summary(user: dict = Depends(auth.get_current_user)):
    tx = await db.payment_transactions.find({"user_id": user["user_id"], "payment_status": {"$in": ["paid", "refunded", "partially_refunded"]}},
                                            {"_id": 0, "session_id": 1, "title": 1, "amount_total": 1, "tax": 1, "mode": 1,
                                             "payment_status": 1, "refunded_amount": 1, "created_at": 1}).sort("created_at", -1).to_list(100)
    invoices = []
    cust = await db.stripe_customers.find_one({"user_id": user["user_id"], "mode": MODE}, {"_id": 0})
    if cust and _full_account():
        try:
            invoices = await _s(_list_invoices, cust["customer_id"])
        except stripe.error.StripeError as e:
            logger.warning(f"invoice list failed: {e}")
    return {"payments": tx, "invoices": invoices, "portal_available": bool(cust) and _full_account(),
            "full_account": _full_account()}


@router.post("/billing/portal")
async def billing_portal(body: OriginIn, user: dict = Depends(auth.get_current_user)):
    cust = await db.stripe_customers.find_one({"user_id": user["user_id"], "mode": MODE}, {"_id": 0})
    if not cust or not _full_account():
        raise HTTPException(status_code=400, detail="No Stripe billing account yet. Make a purchase first.")
    try:
        await _s(_ensure_portal_config)
        s = await _s(stripe.billing_portal.Session.create, customer=cust["customer_id"], return_url=f"{body.origin_url.rstrip('/')}/billing")
    except stripe.error.StripeError as e:
        raise HTTPException(status_code=502, detail=e.user_message or "Stripe could not open billing management")
    return {"url": s.url}


# ---------------------------------------------------------------- creators (Connect, 80% to the creator)
def _creator_out(c: Optional[dict]) -> dict:
    if not c:
        return {"connected": False}
    return {"connected": True, "account_id": c["account_id"], "charges_enabled": bool(c.get("charges_enabled")),
            "payouts_enabled": bool(c.get("payouts_enabled")), "details_submitted": bool(c.get("details_submitted"))}


def _v2_status(account_id: str) -> dict:
    a = CLIENT.v2.core.accounts.retrieve(account_id, {"include": V2_INCLUDE})
    cap = a.configuration.recipient.capabilities.stripe_balance.stripe_transfers
    entries = getattr(a.requirements, "entries", None) or []
    due = [e for e in entries if getattr(e, "minimum_deadline", None) and e.minimum_deadline.status in ("currently_due", "past_due")]
    active = cap.status == "active"
    return {"charges_enabled": active, "payouts_enabled": active, "details_submitted": active or not due, "transfer_status": cap.status}


async def _refresh_creator(c: dict) -> dict:
    try:
        upd = await _s(_v2_status, c["account_id"])
        await db.creators.update_one({"user_id": c["user_id"], "mode": MODE}, {"$set": upd})
        return {**c, **upd}
    except stripe.error.StripeError as e:
        logger.warning(f"creator refresh failed: {e}")
        return c


@router.get("/creators/me")
async def creator_me(user: dict = Depends(auth.get_current_user)):
    c = await db.creators.find_one({"user_id": user["user_id"], "mode": MODE}, {"_id": 0})
    if c and _full_account():
        c = await _refresh_creator(c)
    items = [i["item_id"] async for i in db.item_creators.find({"creator_user_id": user["user_id"]}, {"_id": 0})]
    sales = await db.payment_transactions.find({"item_id": {"$in": items}, "payment_status": "paid", "creator_account": {"$ne": None}},
                                               {"_id": 0, "amount_total": 1, "title": 1, "created_at": 1}).to_list(500)
    return {**_creator_out(c), "available": _full_account(), "share": CREATOR_SHARE,
            "items": [STORE_MAP[i]["title"] for i in items if i in STORE_MAP],
            "sales_count": len(sales), "earned": round(sum(s.get("amount_total") or 0 for s in sales) * CREATOR_SHARE, 2)}


@router.post("/creators/onboard")
async def creator_onboard(body: OnboardIn, user: dict = Depends(auth.get_current_user)):
    if not _full_account():
        raise HTTPException(status_code=503, detail="Creator payouts need the owner's own Stripe account to be connected")
    country = body.country.lower()
    if len(country) != 2 or not country.isalpha():
        raise HTTPException(status_code=400, detail="Choose your country")
    c = await db.creators.find_one({"user_id": user["user_id"], "mode": MODE}, {"_id": 0})
    try:
        if not c:
            a = await _s(CLIENT.v2.core.accounts.create, {
                "contact_email": user.get("email"), "display_name": (user.get("name") or "WorldWard creator")[:80], "dashboard": "express",
                "identity": {"country": country},
                "defaults": {"responsibilities": {"fees_collector": "application", "losses_collector": "application"}},
                "configuration": {"recipient": {"capabilities": {"stripe_balance": {"stripe_transfers": {"requested": True}}}}},
                "metadata": {"user_id": user["user_id"]}, "include": V2_INCLUDE})
            c = {"user_id": user["user_id"], "account_id": a.id, "name": user.get("name"), "email": user.get("email"),
                 "country": country, "api": "v2", "mode": MODE, "created_at": now_iso()}
            await db.creators.insert_one(dict(c))
        origin = body.origin_url.rstrip("/")
        link = await _s(CLIENT.v2.core.account_links.create, {"account": c["account_id"], "use_case": {
            "type": "account_onboarding", "account_onboarding": {"configurations": ["recipient"],
                                                                 "refresh_url": f"{origin}/creator?refresh=1", "return_url": f"{origin}/creator?done=1"}}})
    except stripe.error.StripeError as e:
        logger.error(f"creator onboarding failed: {e}")
        raise HTTPException(status_code=502, detail=e.user_message or "Stripe could not start creator onboarding")
    return {"url": link.url}


@router.post("/creators/dashboard")
async def creator_dashboard(user: dict = Depends(auth.get_current_user)):
    c = await db.creators.find_one({"user_id": user["user_id"], "mode": MODE}, {"_id": 0})
    if not c or not _full_account():
        raise HTTPException(status_code=400, detail="Connect your Stripe account first")
    try:
        return {"url": (await _s(stripe.Account.create_login_link, c["account_id"])).url}
    except stripe.error.StripeError:
        pass
    try:
        link = await _s(CLIENT.v2.core.account_links.create, {"account": c["account_id"], "use_case": {"type": "account_dashboard"}})
        return {"url": link.url}
    except stripe.error.StripeError as e:
        raise HTTPException(status_code=400, detail=e.user_message or "Finish Stripe onboarding first")


def _admin(user: dict):
    if user.get("role") != "admin":
        raise HTTPException(status_code=403, detail="Admins only")


@router.get("/admin/creators")
async def admin_creators(user: dict = Depends(auth.get_current_user)):
    _admin(user)
    creators = await db.creators.find({"mode": MODE}, {"_id": 0}).to_list(500)
    links = {d["item_id"]: d["creator_user_id"] async for d in db.item_creators.find({}, {"_id": 0})}
    tax = await db.app_settings.find_one({"key": "stripe_tax"}, {"_id": 0})
    tax_status = None
    if _full_account():
        try:
            tax_status = (await _s(stripe.tax.Settings.retrieve)).status
        except stripe.error.StripeError:
            tax_status = "unknown"
    hook = await db.app_settings.find_one({"key": "stripe_webhook_secret"}, {"_id": 0, "url": 1})
    return {"tax_status": tax_status, "webhook_url": (hook or {}).get("url"), "creators": [{"user_id": c["user_id"], "name": c.get("name"), "email": c.get("email"), **_creator_out(c)} for c in creators],
            "assignments": links, "full_account": _full_account(), "tax_enabled": bool(tax and tax.get("value")),
            "key_problem": KEY_PROBLEM}


@router.put("/admin/store/{item_id}/creator")
async def assign_creator(item_id: str, body: CreatorAssignIn, user: dict = Depends(auth.get_current_user)):
    _admin(user)
    item = STORE_MAP.get(item_id)
    if not item or item["kind"] == "subscription":
        raise HTTPException(status_code=400, detail="Creators can be assigned to one-off store items only")
    if not body.creator_user_id:
        await db.item_creators.delete_one({"item_id": item_id})
        return {"item_id": item_id, "creator_user_id": None}
    if not await db.creators.find_one({"user_id": body.creator_user_id, "mode": MODE}):
        raise HTTPException(status_code=404, detail="That person has not connected Stripe as a creator")
    await db.item_creators.update_one({"item_id": item_id}, {"$set": {"creator_user_id": body.creator_user_id, "updated_at": now_iso()}}, upsert=True)
    return {"item_id": item_id, "creator_user_id": body.creator_user_id}


class FlagIn(BaseModel):
    enabled: bool


@router.put("/admin/stripe/tax")
async def set_tax(body: FlagIn, user: dict = Depends(auth.get_current_user)):
    _admin(user)
    if body.enabled and (await _s(stripe.tax.Settings.retrieve)).status != "active":
        raise HTTPException(status_code=400, detail="Finish Stripe Tax setup first: Stripe Dashboard → Tax → add your head office address and registrations")
    await db.app_settings.update_one({"key": "stripe_tax"}, {"$set": {"value": body.enabled}}, upsert=True)
    return {"tax_enabled": body.enabled}


@router.post("/admin/stripe/webhook")
async def setup_webhook(body: OriginIn, user: dict = Depends(auth.get_current_user)):
    _admin(user)
    if not _full_account():
        raise HTTPException(status_code=503, detail="Connect your own Stripe key first")
    url = f"{body.origin_url.rstrip('/')}/api/webhook/stripe"
    events = ["checkout.session.completed", "checkout.session.async_payment_succeeded", "customer.subscription.updated",
              "customer.subscription.deleted", "account.updated", "charge.refunded"]
    try:
        ep = await _s(_register_webhook, url, events)
    except stripe.error.StripeError as e:
        raise HTTPException(status_code=502, detail=e.user_message or "Stripe could not register the webhook")
    await db.app_settings.update_one({"key": "stripe_webhook_secret"}, {"$set": {"value": ep.secret, "url": url}}, upsert=True)
    return {"url": url, "events": events}
