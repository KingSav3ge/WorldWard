# WorldWard (formerly IRGS app) — PRD

## Start here (updated 2026-12-01)
- **Current work order: `plan/WORLDWARD_ALPHA_WORK_ORDER.md`** (rise-needs-3 in the app, Alpha-grade narration, a sustained play journey, six open issues).
- Work on and save to the `Emergent` branch of KingSav3ge/WorldWard. Do not start new branches from older points: `emergent-nov-29` began before the 28 Nov clean-up and brought back removed folders and the admin password.
- This app is also kept in `main` under `Emergent/` (WorldWard 3.5.6). Claude brings reviewed Emergent-branch work into it; nothing on this branch is unmerged.
- Engine: `worldward/` is WorldWard 3.5.6 (main 7fcb321, Engine 24815f6). `scripts/refresh_worldward.sh` updates it from newer main on restart.
- Never commit secrets: the admin login, Stripe and other keys come from `backend/.env` or the environment; tests read ADMIN_USERNAME / ADMIN_PASSWORD and skip without them. Do not re-add `codex_332/` or `branches/`: they came back on 1 Dec because they still exist in the Emergent workspace. Delete `/app/codex_332` and `/app/branches` from the workspace itself (they are now in .gitignore), and keep the old admin password out of docs and test reports.

## Original problem statement
IRGS / WorldWard (T!DEMARCH Studios, powered by Fulcrum Engine): a playable simulation with accounts, AI voice & media and a content store.
Approved plan (Nov 2026): keep this app's look, accounts, library, store, wishlist, voice and painting, but **every gameplay decision moves to the official WorldWard Fulcrum Engine 3.5.0 host**. AI only narrates committed results and suggests listed actions.

## Architecture (current)
- Official host: `KingSav3ge/WorldWard` main (joined repo, 3.5.0) cloned to `/app/upstream_ww/WorldWard` (gitignored; `scripts/setup_worldward.sh` re-clones). `scripts/worldward_host.py` → copied to `emergent_host.py`; runs `IRGS_Web/server.py` make_server on 127.0.0.1:8765 with saves in `/app/worldward_data/saves` (gitignored). Started by the FastAPI startup (`worldward.ensure_host`), survives reloads; logs `/var/log/supervisor/worldward.log`.
- `backend/worldward.py` (`/api/ww/*`): host proxy (Host + X-IRGS-Token headers), per-user ownership (Mongo `ww_campaigns`), engine-committed results (`ww_results`), AI narration/suggest/paint/portrait, storybook shares, public `/api/s/{id}` + `/api/public/stories/{id}`.
  - library, starts/{entry}/options|preview|create, rise/preview|create, campaigns list/get, `campaigns/{cid}/engine/{intent|communication|process}/{prepare|execute|status}`, withdraw-declaration, chronicle, results, trash/restore/archive/delete-forever, narrate, suggest, paint, portrait, shares.
  - Creation request ids prefixed with user_id (≤60 chars client part).
- `backend/server.py`: auth (admin + email/password + Emergent Google), catalogue v0.5 + wishlist + admin concept visibility, files, voice TTS/STT, store (SIMULATED). Old simulation (engine.py, playthroughs, characters, saves, NPC turns, pass-time) REMOVED; old collections dropped.
- Frontend: Library (1415 + Rise start cards, 37 Century references, concepts/wishlist), StartSetup (/start/:entryId, Quick/Guided/Detailed, start-mode review), RiseSetup (/rise, needs profile toggle), Play (story feed oldest→newest, listed actions, composer with drafts, review dialog confirm/edit/withdraw, AI suggest, speech/offers, process controls, lost-reply recovery, withdraw recorded intent), Chronicle (engine records), Campaigns (archive/trash/restore/delete), Storybook.

## Implemented
- Earlier (2026-06 → 10): Oxblood & Bone UI, auth, store (mocked), voice, painting, 44-concept catalogue, creation modes, wishlist (iteration 10 tests).
- 2026-11-28: WorldWard Fulcrum Engine 3.5.0 migration (Phase 1). Iteration 8 report: backend 19/19, frontend ~90%, then fixed: unresolved-intent soft-lock (withdraw), trashed shares hidden, rid length, review dialog on lost reply, recorded-person name, speech words cleared.

- 2026-11-28 (later): Mobile menu (Sheet at <768px), Animated Moments (Kling v3 image-to-video via Emergent Universal Key, `backend/fal_video.py`; Narrator Plan or admin, 3 clips/day, painted or cinematic, stored mp4 in object storage, shown in Play feed + Storybook), Stripe (`backend/payments.py`): card checkout for one-off items (invoice_creation receipts) and the Narrator Plan subscription, status polling + idempotent fulfilment, webhook `/api/webhook/stripe` (secret registered by admin button, stored in app_settings), Billing page (/billing: invoices + customer portal), Creator page (/creator: Express onboarding, dashboard link, earnings), admin panel in Store (assign creator per item → destination charge with 20% application fee; tax toggle → automatic_tax). Iteration 9: backend 33/33; Stripe hosted payment not automatable (needs manual 4242 test).
  - On the shared test key `sk_test_emergent` (proxy) only Checkout works; Connect, portal, invoices list, tax and webhook registration require the owner's own STRIPE_API_KEY (secrets card).

- 2026-11-28 (latest): Gifts (`backend/commerce.py` + payments gift checkout; buyer shares a /gift/{code} link; plan gifts 1/2/4/6/9/12 months, 10% off 6–9, 20% off 12, no renewal), play-time heartbeat (`/api/ww/heartbeat`, db.play_minutes), admin refunds (price − 20% per full hour played since purchase; studio covers it, no reverse_transfer; access revoked), creator monthly statements (CSV + PDF via reportlab), animated storybook cover (cover_video + og:video). Iteration 10 test report: /app/test_reports/iteration_10.json (review before next work).
  - 2026-11-30: Adopted Claude's Emergent-branch work (KingSav3ge/IRGS branch `Emergent` bb3b6c2): vendored engine in `/app/worldward` (VENDOR.json, WorldWard 3.5.5 = main 7ba06d0; layout FulcrumEngine/ WorldWard/ catalog/), `scripts/vendor_fulcrum.py`, new `scripts/worldward_host.py` (vendor hash checks), `backend/billing_rules.py` (gift-day banking after a paid period, partial-refund status, plan expiry), webhook partial-refund fix + startup reconcile, Billing gift label, Rise needs toggle → `rise-needs-2`.
  - Added `scripts/refresh_worldward.sh` + `worldward.refresh_engine()`: on each backend start, fetch newest WorldWard main into /app/upstream_ww/WorldWard, vendor into /app/worldward_data/stage, trial-start on :8799, swap in only on success (previous copy kept in worldward_data/worldward.prev); status in worldward_data/refresh_status.json, shown in Library when failed. WORLDWARD_ROOT=/app/worldward.
  - Cleared all old campaigns/results/clips/shares/media. Library now lists reference-only worlds (World of Kira).
  - Iteration 11 (3.5.5 regression) passed; follow-ups fixed: charge.refunded sets partially_refunded on orders/transactions, new Stripe subscription keeps unused gift time (gift_days carry-over), Billing shows readable refund status + amount, storybook-cover test skips when its fixture campaign is gone.

## User choices
- Engine move first, then Stripe.
- Stripe: user's OWN existing Stripe account (Flow B: key via the secure secrets card, never in chat); scope = campaign purchases, narrator subscription, invoices/receipts, player billing page, Creator payouts via Connect with an 80/20 creator/platform split; tax: "Stripe calculates tax, I file it" (confirmed). Creators: admin assigns creators to store items. Video: Narrator-plan players, a few clips/day, painted or cinematic.
- Payments PayPal/Paystack/Razorpay and ElevenLabs stay SIMULATED until keys are given.
- Preview only; no external deployment.

## Backlog
- P0: owner verifies a 4242 test payment manually (hosted page not automatable); owner completes Stripe Tax setup (head office + registrations) then flips the admin tax switch; complete a test creator onboarding.
- Stripe state (2026-11-28): preview uses the owner's TEST secret key (live key saved for publishing; account CA, live charges not yet enabled). Connect uses Accounts v2 (recipient config, express dashboard, v2 account_links); customers/creators stored per mode (test/live). Webhook registered at preview /api/webhook/stripe (secret in app_settings). Portal config auto-created.
- P1: richer voices, more image models, newer Emergent sign-in.
- P2: Creator / World Builder preview using engine authoring contracts; 3.5.1 content; Marketplace; admin AI-network console.

## 2026-12-01
- Adopted the Emergent branch (1dfdb6e: README, PRD "Start here", test files that read the admin login from backend/.env). Engine refreshed to WorldWard 3.5.6 (main 7fcb321, Engine 24815f6); game unchanged from 3.5.5.
- refresh_worldward.sh: the official checks need Python 3.12+, so the script now uses a uv-managed 3.12 for them and also stages worldward_host.py. Before this fix every refresh failed and the app stayed on the last working engine.
- Admin password changed via secrets (ADMIN_PASSWORD); seed_admin rehashes on startup; the old password is rejected (401).
- Tests: test_share and test_suggest_and_narrate now record their own turn (xdist loadscope runs classes on separate workers). Backend suite: 53 passed, 1 skipped.
- Open from the 2026-12-01 code review (not yet fixed): gift days rounded down to whole days on carry-over and refunds; refunds on Narrator Plan subscriptions not matched by the Stripe webhook; follow-up partial refunds blocked; live shares still work after Trash; simulated and Stripe checkout both write the same plan record; engine host stopped before the new one is confirmed working.

## 2026-12-01 (iteration 12)
- What's new note: the Library shows the official WorldWard release notes for the running edition (worldward_notes/CHANGES_<ver>.md, copied by refresh_worldward.sh) until the player closes it (users.whats_new_seen). API: GET /api/ww/whats-new, POST /api/ww/whats-new/dismiss.
- Simulated checkout retired: POST /api/store/checkout returns 410; PayPal/Paystack/Razorpay show as disabled "Coming soon". Stripe is the only way to buy.
- Billing: gift time uses exact days (365/12 per month); carry-over uses fractional days. The charge.refunded webhook finds subscription purchases (refund_payment_intent, or invoice → subscription). Admins can refund again on partly refunded purchases, with an amount they can edit up to what is left.
- Trash ends live/snapshot shares (ended_by: trash); restore does not reactivate them.
- Tests: iteration_12 passed (backend 61 passed/1 skipped, frontend flows 100%). cs_test_refundcheck is now fully refunded in Stripe test mode.
- Open: refunds made directly in the Stripe Dashboard update status but do not end access; the engine-host swap during an update is not yet guarded.

## 2026-12-01 (iteration 13)
- Refunds made in the Stripe Dashboard end access: charge.refunded → payments.end_access (once per purchase via access_ended; cancels the subscription; removes only a banked gift's days; revokes only the entitlement from that purchase). The admin refund uses the same function.
- Release notes archive: a "Release notes" link under the engine version opens every edition's notes this app has run (GET /api/ww/release-notes; worldward_notes/ is filled by refresh_worldward.sh only for editions that are running or swapped in).
- Gift reminders: Emergent managed email (backend/emails.py; EMAIL_FROM_NAME=WorldWard). Cron .emergent/crons.yml "gift-reminders" daily 15:00 UTC → POST /api/cron/gift-reminders (Bearer WEBHOOK_CRON_SECRET, idempotent on run id). Buyers get up to 3 reminders, at 7/14/21 days, while the gift is unclaimed.
- Engine swap safety: the trial host runs on a copy of the real saves and must list the same number of campaigns as the live host. After the swap, refresh_engine checks the new host and rolls back to worldward.prev if it fails.
- Test buyer for email: delivered@resend.dev / Passw0rd!. Tests: iteration_13 (one bug fixed afterwards: end_access matched missing subscription ids).

## 2026-12-01 (iteration 14)
- Emails (backend/emails.py, Emergent managed): gift-claimed email to the buyer; refund receipt for each new refunded total (admin or Stripe Dashboard), plus a one-time note to the friend for gifts; plan-ending reminder (cron "plan-ending" 15:30 UTC) for cancelled or gift plans ending within 3 days, once per end date.
- The daily gift-reminders cron also re-sends failed gift-claimed emails, receipts and friend notes. Sends are spaced out and retried on 429.
- Storybook share by email: the share dialog (Chronicle + Play side panel) has an envelope link that opens the player's own email app (mailto). The app never sends to an address the player types (anti-relay rule).
- Chronicle shows JSON-shaped engine records as readable lines. Fixed share dialog overflow.
- Tests: iteration_14 (backend 78 passed/1 skipped; frontend flows passed).

## 2026-12-01 (iteration 15)
- Email preferences on Billing (gift_reminders, plan_ending, new_chapters; on by default) via GET/PUT /api/account/email-prefs. Receipts and gift-claimed notices are always sent.
- Follow live storybooks: signed-in non-owners use the Follow button on /story/:id (GET/POST/DELETE /api/ww/stories/{id}/follow). Every 8 committed results starts a new chapter, which triggers emails.notify_new_chapter: one email per follower per chapter (chapter_notices.sent).
- Public gift preview: /gift/:code is public (GET /api/public/gifts/{code}, no account data), with a framed cover image and description. "Sign in to claim" returns to the gift after login (AuthPage honours location.state.from).
- Tests: iteration_15, 86 passed/1 skipped; minor fixes applied afterwards.

## 2026-12-01 (iteration 16)
- Speech to text (Emergent managed OpenAI Whisper `whisper-1`, POST /api/voice/stt): a Speak button on the Play composer types the player's spoken words into the editable draft; the player still reviews and confirms. Checked end to end with a TTS-generated clip.
- One-click unsubscribe: gift-reminder, plan-ending and new-chapter emails have a signed "Stop these emails" link (GET /api/email/unsubscribe?u&k&t, HMAC with JWT_SECRET) that turns off that preference and shows a confirmation page.
