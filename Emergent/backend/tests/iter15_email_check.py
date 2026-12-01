# Iteration 15 in-process helper: runs emails.* jobs scoped to test records, counting sends.
# Usage: python tests/iter15_email_check.py <mode> <json-args>; prints "RESULT {...}".
import asyncio
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import emails  # noqa: E402

SENT = []
_real_send = emails.send_email


async def _counting_send(*, to, subject, html):
    SENT.append({"to": to, "subject": subject, "html": html})
    if MODE == "chapter":
        assert to.endswith("@resend.dev"), to  # only Resend test inboxes
        return await _real_send(to=to, subject=subject, html=html)
    return "fake-id"  # opt-out checks: never really send


class _EntProxy:
    def __init__(self, real, uid):
        self.real, self.uid = real, uid

    def find(self, q, *a, **k):
        return self.real.find({**q, "user_id": self.uid}, *a, **k)

    def __getattr__(self, n):
        return getattr(self.real, n)


class _DbProxy:
    def __init__(self, real, uid):
        self.real, self.entitlements = real, _EntProxy(real.entitlements, uid)

    def __getattr__(self, n):
        return getattr(self.real, n)


async def main(mode, args):
    emails.send_email = _counting_send
    emails.SEND_GAP_SECONDS = 0.2
    out = {}
    if mode == "chapter":
        await emails.notify_new_chapter(args["cid"], args["chapter"])
        out["first"] = [s["to"] for s in SENT]
        out["first_html_ok"] = all(f"/story/{args['share_id']}" in s["html"] and f"Chapter {args['chapter']}" in s["html"] for s in SENT)
        n = len(SENT)
        await emails.notify_new_chapter(args["cid"], args["chapter"])
        out["second"] = [s["to"] for s in SENT[n:]]
    elif mode == "gift_reminders":
        orig = emails.due_gifts_filter
        emails.due_gifts_filter = lambda now: {**orig(now), "gift_code": {"$in": args["codes"]}}
        out["count"] = await emails.send_gift_reminders("https://example.test")
        out["to"] = [s["to"] for s in SENT]
    elif mode == "plan_ending":
        emails.db = _DbProxy(emails.db, args["uid"])
        out["count"] = await emails.send_plan_ending_reminders("https://example.test")
        out["to"] = [s["to"] for s in SENT]
    print("RESULT " + json.dumps(out))


MODE = sys.argv[1]
asyncio.run(main(MODE, json.loads(sys.argv[2])))
