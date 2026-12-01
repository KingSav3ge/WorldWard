"""Gifts, play-time tracking, admin refunds (hours-played rule) and creator monthly statements."""
import csv
import io
import logging
from datetime import datetime, timedelta, timezone
from typing import Optional

import stripe
from fastapi import APIRouter, HTTPException, Depends
from fastapi.responses import Response
from pydantic import BaseModel

from db import db, now_iso
from billing_rules import gift_days, paid_plan_running, plan_expiry, valid_month
import auth
from payments import STORE_MAP, CREATOR_SHARE, GIFT_MONTHS, gift_price, _s, _admin, MODE, _full_account

logger = logging.getLogger("irgs.commerce")
router = APIRouter(prefix="/api")
REFUND_STEP = 0.20  # each completed hour played since purchase removes 20% of the price
REFUNDABLE = ("paid", "partially_refunded")


# ---------------------------------------------------------------- play time (real minutes on the Play screen)
@router.post("/ww/heartbeat")
async def heartbeat(user: dict = Depends(auth.get_current_user)):
    minute = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M")
    await db.play_minutes.update_one({"user_id": user["user_id"], "minute": minute},
                                     {"$setOnInsert": {"at": now_iso()}}, upsert=True)
    return {"ok": True}


async def hours_played(user_id: str, since_iso: str) -> float:
    n = await db.play_minutes.count_documents({"user_id": user_id, "at": {"$gte": since_iso}})
    return round(n / 60, 2)


def refund_amount(price: float, hours: float) -> float:
    return round(max(0.0, price * (1 - REFUND_STEP * int(hours))), 2)


# ---------------------------------------------------------------- gifts
@router.get("/gifts/prices")
async def gift_prices():
    plan = STORE_MAP["sub-elevenlabs-narration"]
    return {"months": [{"months": m, "price": gift_price(plan, m), "discount": int(d * 100)} for m, d in GIFT_MONTHS.items()]}


@router.get("/gifts/mine")
async def my_gifts(user: dict = Depends(auth.get_current_user)):
    return await db.gifts.find({"buyer_id": user["user_id"]}, {"_id": 0, "session_id": 0, "claimed_by": 0}) \
        .sort("created_at", -1).to_list(100)


@router.get("/gifts/{code}")
async def gift_preview(code: str, user: dict = Depends(auth.get_current_user)):
    g = await db.gifts.find_one({"gift_code": code}, {"_id": 0})
    if not g:
        raise HTTPException(status_code=404, detail="This gift link is not valid")
    buyer = await db.users.find_one({"user_id": g["buyer_id"]}, {"_id": 0, "name": 1})
    return {"title": g["title"], "months": g.get("months"), "message": g.get("message"), "recipient_name": g.get("recipient_name"),
            "from": (buyer or {}).get("name") or "A friend", "status": g["status"], "own": g["buyer_id"] == user["user_id"]}


@router.post("/gifts/{code}/claim")
async def claim_gift(code: str, user: dict = Depends(auth.get_current_user)):
    g = await db.gifts.find_one({"gift_code": code}, {"_id": 0})
    if not g:
        raise HTTPException(status_code=404, detail="This gift link is not valid")
    if g["buyer_id"] == user["user_id"]:
        raise HTTPException(status_code=400, detail="Share this link with your friend; they claim it on their account")
    done = await db.gifts.find_one_and_update({"gift_code": code, "status": "unclaimed"},
                                              {"$set": {"status": "claimed", "claimed_by": user["user_id"], "claimed_at": now_iso()}})
    if not done:
        raise HTTPException(status_code=400, detail=f"This gift is already {g['status']}")
    item = STORE_MAP[g["item_id"]]
    key = {"user_id": user["user_id"], "item_id": item["id"]}
    cur = await db.entitlements.find_one(key, {"_id": 0})
    now = datetime.now(timezone.utc)
    if item["kind"] == "subscription" and paid_plan_running(cur, now):
        # Keep the Stripe subscription untouched; the gift months start when the paid period ends.
        await db.entitlements.update_one(key, {"$inc": {"gift_days": gift_days(g["months"])}, "$push": {"gift_codes": code}})
        cur = await db.entitlements.find_one(key, {"_id": 0})
        return {"claimed": True, "title": item["title"], "banked": True,
                "expires_at": plan_expiry(cur).isoformat(), "gift_days": cur.get("gift_days", 0)}
    upd = {"kind": item["kind"], "title": item["title"], "provider": "gift", "gift_code": code, "granted_at": now_iso(),
           "cancelled": True, "revoked": False}
    if item["kind"] == "subscription":
        # Stack after any remaining time, including gift days banked on an ended Stripe plan.
        end = plan_expiry(cur)
        start = max(now, end) if end else now
        upd["expires_at"] = (start + timedelta(days=gift_days(g["months"]))).isoformat()
        upd["gift_days"] = 0
    else:
        upd["expires_at"] = None
    await db.entitlements.update_one(key, {"$set": upd}, upsert=True)
    return {"claimed": True, "title": item["title"], "banked": False, "expires_at": upd["expires_at"]}


# ---------------------------------------------------------------- admin refunds
async def _payment_row(t: dict) -> dict:
    gift = await db.gifts.find_one({"session_id": t["session_id"]}, {"_id": 0}) if t.get("gift") else None
    player = (gift or {}).get("claimed_by") or (None if gift else t["user_id"])
    paid_at = t.get("updated_at") or t["created_at"]
    hours = await hours_played(player, paid_at) if player else 0.0
    price = t.get("amount_total") if t.get("amount_total") is not None else t.get("amount", 0)
    buyer = await db.users.find_one({"user_id": t["user_id"]}, {"_id": 0, "email": 1, "name": 1})
    done = t.get("refunded_amount") or 0
    left = max(0.0, round(price - done, 2))
    refundable = t["payment_status"] in REFUNDABLE and left > 0
    # The hours-played rule caps the total refund; earlier refunds count towards it.
    suggested = max(0.0, round(min(left, refund_amount(price, hours) - done), 2)) if refundable else 0
    return {"session_id": t["session_id"], "title": t.get("title"), "buyer": (buyer or {}).get("email"), "amount": price,
            "paid_at": paid_at, "hours_played": hours, "gift": bool(t.get("gift")), "gift_status": (gift or {}).get("status"),
            "status": t["payment_status"], "refunded_amount": done, "remaining": left, "refundable": refundable,
            "suggested_refund": suggested}


@router.get("/admin/payments")
async def admin_payments(user: dict = Depends(auth.get_current_user)):
    _admin(user)
    txs = await db.payment_transactions.find({"payment_status": {"$in": ["paid", "refunded", "partially_refunded"]}}, {"_id": 0}) \
        .sort("created_at", -1).to_list(200)
    return [await _payment_row(t) for t in txs]


def _refund_target(t: dict) -> dict:
    if t.get("payment_intent_id"):
        return {"payment_intent": t["payment_intent_id"]}
    if t.get("subscription_id"):
        subn = stripe.Subscription.retrieve(t["subscription_id"])
        pays = stripe.InvoicePayment.list(invoice=subn.latest_invoice, limit=1).data
        pi = pays[0].payment.payment_intent if pays else None
        if pi:
            return {"payment_intent": pi}
    raise HTTPException(status_code=400, detail="Stripe has no refundable payment for this purchase")


class RefundIn(BaseModel):
    amount: Optional[float] = None


@router.post("/admin/payments/{session_id}/refund")
async def admin_refund(session_id: str, body: Optional[RefundIn] = None, user: dict = Depends(auth.get_current_user)):
    _admin(user)
    if not _full_account():
        raise HTTPException(status_code=503, detail="Refunds need your own Stripe key")
    t = await db.payment_transactions.find_one({"session_id": session_id}, {"_id": 0})
    if not t or t["payment_status"] not in REFUNDABLE:
        raise HTTPException(status_code=400, detail="Only a paid or partly refunded purchase can be refunded")
    row = await _payment_row(t)
    if not row["refundable"]:
        raise HTTPException(status_code=400, detail="Nothing is left to refund on this purchase")
    first = t["payment_status"] == "paid"
    amount = row["suggested_refund"] if body is None or body.amount is None else round(body.amount, 2)
    if amount < 0 or amount > row["remaining"] or (not first and amount <= 0):
        raise HTTPException(status_code=400, detail=f"Enter an amount between $0.01 and ${row['remaining']:.2f}")
    if amount > 0:
        target = await _s(_refund_target, t)
        if not t.get("payment_intent_id"):
            # Lets the charge.refunded webhook find subscription purchases.
            await db.payment_transactions.update_one({"session_id": session_id}, {"$set": {"refund_payment_intent": target["payment_intent"]}})
        try:
            # The studio covers the refund: the creator's transfer is never reversed.
            await _s(stripe.Refund.create, **target, amount=int(round(amount * 100)), reverse_transfer=False,
                     refund_application_fee=False, metadata={"session_id": session_id, "hours_played": str(row["hours_played"])})
        except stripe.error.StripeError as e:
            raise HTTPException(status_code=502, detail=e.user_message or "Stripe could not refund this payment")
    if first and t.get("subscription_id"):
        try:
            await _s(stripe.Subscription.cancel, t["subscription_id"])
        except stripe.error.StripeError as e:
            logger.warning(f"subscription cancel failed: {e}")
    total = round((t.get("refunded_amount") or 0) + amount, 2)  # add to any earlier refund
    full = total >= row["amount"]
    await db.payment_transactions.update_one({"session_id": session_id}, {"$set": {
        "payment_status": "refunded" if full else "partially_refunded", "status": "refunded", "refunded_amount": total,
        "refunded_at": now_iso(), "refund_hours": row["hours_played"]}})
    await db.orders.update_one({"order_id": session_id}, {"$set": {"status": "refunded", "refunded_amount": total}})
    gift = await db.gifts.find_one({"session_id": session_id}, {"_id": 0})
    holder = (gift or {}).get("claimed_by") if gift else t["user_id"]
    if gift:
        await db.gifts.update_one({"session_id": session_id}, {"$set": {"status": "refunded"}})
    if holder and first:
        key = {"user_id": holder, "item_id": t["item_id"]}
        ent = await db.entitlements.find_one(key, {"_id": 0})
        if gift and gift["gift_code"] in ((ent or {}).get("gift_codes") or []):
            # A banked gift: remove only its days, never the recipient's own paid plan.
            days = min(gift_days(gift.get("months") or 0), float(ent.get("gift_days") or 0))
            await db.entitlements.update_one(key, {"$inc": {"gift_days": -days}, "$pull": {"gift_codes": gift["gift_code"]}})
        else:
            await db.entitlements.update_one(key, {"$set": {"expires_at": now_iso(), "revoked": True, "cancelled": True}})
    return {"refunded": amount, "refunded_total": total, "hours_played": row["hours_played"], "full": full}


# ---------------------------------------------------------------- creator statements
async def _creator_months(user_id: str) -> dict:
    items = [i["item_id"] async for i in db.item_creators.find({"creator_user_id": user_id}, {"_id": 0})]
    cr = await db.creators.find_one({"user_id": user_id, "mode": MODE}, {"_id": 0})
    txs = await db.payment_transactions.find({"item_id": {"$in": items}, "creator_account": (cr or {}).get("account_id", "-"),
                                              "payment_status": {"$in": ["paid", "refunded", "partially_refunded"]}}, {"_id": 0}) \
        .sort("created_at", 1).to_list(5000)
    months: dict = {}
    for t in txs:
        m = t["created_at"][:7]
        gross = t.get("amount_total") or t.get("amount") or 0
        months.setdefault(m, {"month": m, "sales": [], "payouts": []})["sales"].append({
            "date": t["created_at"][:10], "item": t.get("title"), "gross": gross, "share": round(gross * CREATOR_SHARE, 2),
            "refunded_by_studio": t.get("refunded_amount") or 0})
    if cr and _full_account():
        try:
            for p in (await _s(stripe.Payout.list, limit=100, stripe_account=cr["account_id"])).data:
                m = datetime.fromtimestamp(p.arrival_date, tz=timezone.utc).strftime("%Y-%m")
                months.setdefault(m, {"month": m, "sales": [], "payouts": []})["payouts"].append({
                    "date": datetime.fromtimestamp(p.arrival_date, tz=timezone.utc).strftime("%Y-%m-%d"),
                    "amount": p.amount / 100, "currency": p.currency.upper(), "status": p.status})
        except stripe.error.StripeError as e:
            logger.info(f"payout list unavailable: {e}")
    for v in months.values():
        v["gross"] = round(sum(s["gross"] for s in v["sales"]), 2)
        v["share"] = round(sum(s["share"] for s in v["sales"]), 2)
        v["paid_out"] = round(sum(p["amount"] for p in v["payouts"] if p["status"] == "paid"), 2)
    return months


@router.get("/creators/statements")
async def statements(user: dict = Depends(auth.get_current_user)):
    return sorted((await _creator_months(user["user_id"])).values(), key=lambda v: v["month"], reverse=True)


def _pdf(month: dict, name: str) -> bytes:
    from reportlab.lib.pagesizes import letter
    from reportlab.pdfgen import canvas
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=letter)
    y = 740
    def line(text, size=10, gap=16, bold=False):
        nonlocal y
        if y < 60:
            c.showPage(); y = 740
        c.setFont("Helvetica-Bold" if bold else "Helvetica", size)
        c.drawString(56, y, text)
        y -= gap
    line("T!DEMARCH Studios · WorldWard", 16, 24, True)
    line(f"Creator statement for {month['month']} · {name}", 12, 22)
    line(f"Sales: {len(month['sales'])}   Gross: ${month['gross']:.2f}   Your 80% share: ${month['share']:.2f}   Paid out: ${month['paid_out']:.2f}", 10, 26, True)
    line("Sales", 12, 18, True)
    for s in month["sales"]:
        note = f"  (studio refunded ${s['refunded_by_studio']:.2f}; your share is kept)" if s["refunded_by_studio"] else ""
        line(f"{s['date']}   {s['item'][:48]}   gross ${s['gross']:.2f}   share ${s['share']:.2f}{note}")
    line("", gap=10)
    line("Payouts", 12, 18, True)
    for p in month["payouts"] or [{"date": "-", "amount": 0, "currency": "", "status": "none this month"}]:
        line(f"{p['date']}   {p['amount']:.2f} {p['currency']}   {p['status']}")
    line("", gap=10)
    line("Amounts before Stripe fees and taxes. Payouts are made by Stripe to your connected account.", 8)
    c.save()
    return buf.getvalue()


@router.get("/creators/statements/{month}.{fmt}")
async def statement_download(month: str, fmt: str, user: dict = Depends(auth.get_current_user)):
    if fmt not in ("csv", "pdf") or not valid_month(month):
        raise HTTPException(status_code=404, detail="Not found")
    data = (await _creator_months(user["user_id"])).get(month)
    if not data:
        raise HTTPException(status_code=404, detail="No activity in that month")
    fname = f"worldward-creator-statement-{month}.{fmt}"
    headers = {"Content-Disposition": f'attachment; filename="{fname}"'}
    if fmt == "pdf":
        return Response(_pdf(data, user.get("name") or user.get("email")), media_type="application/pdf", headers=headers)
    out = io.StringIO()
    w = csv.writer(out)
    w.writerow(["type", "date", "item", "gross_usd", "creator_share_usd", "studio_refund_usd", "payout_amount", "currency", "payout_status"])
    for s in data["sales"]:
        w.writerow(["sale", s["date"], s["item"], f"{s['gross']:.2f}", f"{s['share']:.2f}", f"{s['refunded_by_studio']:.2f}", "", "", ""])
    for p in data["payouts"]:
        w.writerow(["payout", p["date"], "", "", "", "", f"{p['amount']:.2f}", p["currency"], p["status"]])
    w.writerow(["total", month, "", f"{data['gross']:.2f}", f"{data['share']:.2f}", "", f"{data['paid_out']:.2f}", "", ""])
    return Response(out.getvalue(), media_type="text/csv", headers=headers)

