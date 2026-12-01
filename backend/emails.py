"""Transactional email (Emergent managed, Resend) and the weekly gift-claim reminder cron."""
import hmac
import os
import re
import ipaddress
import logging
from datetime import datetime, timedelta, timezone
from html import escape
from html.parser import HTMLParser
from typing import Optional
from urllib.parse import urlparse

import httpx
from dotenv import load_dotenv
from fastapi import APIRouter, BackgroundTasks, HTTPException, Request

load_dotenv()

from db import db, now_iso  # noqa: E402

logger = logging.getLogger("irgs.emails")
router = APIRouter(prefix="/api")

# Emergent managed email proxy: a constant so it survives deployment.
EMAIL_BASE_URL = "https://integrations.emergentagent.com"
EMAIL_KEY = os.environ["EMERGENT_EMAIL_KEY"]
EMAIL_FROM_NAME = os.environ["EMAIL_FROM_NAME"]
EMAIL_REPLY_TO = os.environ.get("EMAIL_REPLY_TO")
CRON_SECRET = os.environ["WEBHOOK_CRON_SECRET"]
REMINDER_EVERY_DAYS = 7
MAX_REMINDERS = 3

# ---------------------------------------------------------------- guardrail gate (playbook, unchanged)
_SHORTENERS = ("bit.ly", "tinyurl.com", "t.co", "is.gd", "cutt.ly", "goo.gl", "rebrand.ly")
_CRED_ASK = ("reply with your password", "reply with the code", "send your password", "cvv",
             "send us your password", "enter your password below", "confirm your card number",
             "your full card number", "seed phrase", "recovery phrase", "verify your card",
             "social security number", "confirm your bank details")
_HOSTISH = re.compile(r"\b(?:https?://)?((?:[a-z0-9-]+\.)+[a-z]{2,})", re.I)


def _host_ok(host: str) -> bool:
    if not host or "xn--" in host:
        return False
    try:
        ipaddress.ip_address(host)
        return False
    except ValueError:
        pass
    return not any(host == s or host.endswith("." + s) for s in _SHORTENERS)


def _same_site(shown: str, real: str) -> bool:
    return shown == real or real.endswith("." + shown) or shown.endswith("." + real)


class _EmailScan(HTMLParser):
    def __init__(self):
        super().__init__()
        self.tags, self.urls, self.anchors = set(), [], []
        self._href, self._text = None, []

    def handle_starttag(self, tag, attrs):
        self.tags.add(tag.lower())
        self.urls += [v for k, v in attrs if k.lower() in ("href", "src") and v]
        if tag.lower() == "a":
            self._href = dict((k.lower(), v) for k, v in attrs).get("href")
            self._text = []

    def handle_data(self, data):
        if self._href is not None:
            self._text.append(data)

    def handle_endtag(self, tag):
        if tag.lower() == "a" and self._href is not None:
            self.anchors.append((self._href, "".join(self._text)))
            self._href, self._text = None, []


def _assert_safe_email(subject: str, html: str) -> None:
    scan = _EmailScan()
    scan.feed(html)
    if scan.tags & {"form", "input", "textarea", "select"}:
        raise ValueError("No forms or input fields in email (G2)")
    body = f"{subject}\n{html}".lower()
    for p in _CRED_ASK:
        if p in body:
            raise ValueError(f"Email asks the recipient for credentials: {p!r} (G2)")
    for url in scan.urls:
        low = url.strip().lower()
        if low.startswith(("mailto:", "tel:", "cid:", "#")):
            continue
        if not low.startswith("https://"):
            raise ValueError(f"Email links/assets must be absolute https: {url!r} (G3)")
        host = urlparse(low).hostname or ""
        if not _host_ok(host) or urlparse(low).username is not None:
            raise ValueError(f"Shortened, numeric-host or credential-bearing URL: {url!r} (G3)")
    for href, text in scan.anchors:
        real = urlparse(href.strip().lower()).hostname or ""
        if not real:
            continue
        for m in _HOSTISH.finditer(text):
            if not _same_site(m.group(1).lower(), real):
                raise ValueError(f"Anchor text {m.group(1)!r} differs from link host {real!r} (G3)")


async def send_email(*, to: str, subject: str, html: str) -> Optional[str]:
    _assert_safe_email(subject, html)
    payload = {"to": [to], "subject": subject, "html": html, "from_name": EMAIL_FROM_NAME}
    if EMAIL_REPLY_TO:
        payload["contact_email"] = EMAIL_REPLY_TO
    async with httpx.AsyncClient(timeout=30) as client:
        resp = await client.post(f"{EMAIL_BASE_URL}/api/v1/email/send", headers={"X-Email-Key": EMAIL_KEY}, json=payload)
    if resp.status_code >= 400:
        try:
            code = resp.json().get("code", "")
        except ValueError:
            code = ""
        if code in ("insufficient_credits", "integration_disabled", "daily_limit_reached"):
            logger.warning(f"Email paused: {code} ({resp.status_code}): {resp.text[:300]}")
        else:
            logger.error(f"Email send failed: {resp.status_code} {resp.text[:300]}")
        return None
    return resp.json().get("id")


# ---------------------------------------------------------------- gift reminders
def _reminder_html(buyer_name: str, title: str, recipient: str, link: str, n: int) -> tuple:
    who = escape(recipient) if recipient else "your friend"
    subject = f"Your {EMAIL_FROM_NAME} gift has not been claimed yet"
    html = (
        '<table role="presentation" width="100%" cellpadding="0" cellspacing="0"><tr><td style="padding:28px;'
        'font-family:Georgia,serif;background:#16120f;color:#efe6d2">'
        f'<p style="font-size:13px;letter-spacing:2px;color:#c9a55a;margin:0 0 14px">{escape(EMAIL_FROM_NAME).upper()}</p>'
        f'<p style="font-size:16px;margin:0 0 12px">Hi {escape(buyer_name or "there")},</p>'
        f'<p style="font-size:15px;line-height:1.6;margin:0 0 12px">The gift you bought, <strong>{escape(title)}</strong>, '
        f'is still waiting for {who}. They have not claimed it yet.</p>'
        '<p style="font-size:15px;line-height:1.6;margin:0 0 18px">You may want to send them the claim link again:</p>'
        f'<p style="margin:0 0 22px"><a href="{escape(link)}" style="background:#8c2a23;color:#efe6d2;padding:11px 20px;'
        'text-decoration:none;font-family:Arial,sans-serif;font-size:14px">Open the gift link</a></p>'
        f'<p style="font-size:12px;color:#9a8f7d;margin:0">Reminder {n} of {MAX_REMINDERS}. We stop reminding you once the gift '
        f'is claimed. Sent by {escape(EMAIL_FROM_NAME)}. We never ask for your password or card details by email.</p>'
        '</td></tr></table>')
    return subject, html


def due_gifts_filter(now: datetime) -> dict:
    """Unclaimed gifts whose next weekly reminder (7, 14, 21 days after purchase) is due."""
    ors = [{"reminders_sent": {"$in": [n, None]} if n == 0 else n,
            "created_at": {"$lte": (now - timedelta(days=REMINDER_EVERY_DAYS * (n + 1))).isoformat()}}
           for n in range(MAX_REMINDERS)]
    return {"status": "unclaimed", "$or": ors}


async def send_gift_reminders(origin: str) -> int:
    now = datetime.now(timezone.utc)
    sent = 0
    async for g in db.gifts.find(due_gifts_filter(now), {"_id": 0}):
        n = int(g.get("reminders_sent") or 0)
        # Claim this reminder slot atomically so overlapping runs never send twice.
        took = await db.gifts.find_one_and_update(
            {"gift_code": g["gift_code"], "status": "unclaimed", "reminders_sent": {"$in": [n, None]} if n == 0 else n},
            {"$set": {"reminders_sent": n + 1, "last_reminded_at": now_iso()}})
        if not took:
            continue
        buyer = await db.users.find_one({"user_id": g["buyer_id"]}, {"_id": 0, "email": 1, "name": 1})
        if not (buyer or {}).get("email"):
            continue
        subject, html = _reminder_html(buyer.get("name"), g["title"], g.get("recipient_name", ""),
                                       f"{origin}/gift/{g['gift_code']}", n + 1)
        try:
            ok = await send_email(to=buyer["email"], subject=subject, html=html)
        except (httpx.HTTPError, ValueError) as e:
            logger.error(f"Gift reminder for {g['gift_code']} failed: {e}")
            ok = None
        if ok:
            sent += 1
        else:
            await db.gifts.update_one({"gift_code": g["gift_code"]}, {"$set": {"reminders_sent": n}})  # retry next run
    logger.info(f"Gift reminders sent: {sent}")
    return sent


def _origin(request: Request) -> str:
    host = request.headers.get("x-forwarded-host") or request.headers.get("host", "")
    return f"https://{host.split(',')[0].strip()}"


@router.post("/cron/gift-reminders")
async def cron_gift_reminders(request: Request, tasks: BackgroundTasks):
    # Cron endpoints must ack 2xx immediately; enqueue/background the actual work.
    auth = request.headers.get("authorization", "")
    token = auth[7:] if auth.startswith("Bearer ") else ""
    if not token or not hmac.compare_digest(token, CRON_SECRET):
        raise HTTPException(status_code=401, detail="Unauthorized")
    try:
        envelope = await request.json()
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid body")
    run_id = request.headers.get("x-webhook-id") or (envelope or {}).get("run_id")
    if not run_id:
        raise HTTPException(status_code=400, detail="Missing run id")
    res = await db.cron_runs.update_one({"run_id": run_id}, {"$setOnInsert": {"run_id": run_id, "job": "gift-reminders",
                                                                             "at": now_iso()}}, upsert=True)
    if res.upserted_id is None:
        return {"accepted": True, "duplicate": True}
    tasks.add_task(send_gift_reminders, _origin(request))
    return {"accepted": True}
