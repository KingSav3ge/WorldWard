# WorldWard (formerly IRGS app) — PRD

## Original problem statement
IRGS / WorldWard (T!DEMARCH Studios, powered by Fulcrum Engine): a playable simulation with accounts, AI voice & media and a content store.
Approved plan (Nov 2026): keep this app's look, accounts, library, store, wishlist, voice and painting, but **every gameplay decision moves to the official WorldWard Fulcrum Engine 3.5.0 host**. AI only narrates committed results and suggests listed actions.

## Architecture (current)
- Official host: vendored in this codebase at `fulcrum/WorldWard` (WorldWard 3.5.0, source commit and Engine/App/Catalog commits pinned in `fulcrum/WorldWard/VENDOR.json`; refresh with `python3 scripts/vendor_fulcrum.py /path/to/WorldWard`). No network clone. `scripts/setup_worldward.sh` copies `scripts/worldward_host.py` to `emergent_host.py` (and mirrors the tree to `WORLDWARD_ROOT` if that points elsewhere); the host checks every vendored file against VENDOR.json, then runs `IRGS_Web/server.py` make_server on 127.0.0.1:8765 with saves in `/app/worldward_data/saves` (gitignored). Started by the FastAPI startup (`worldward.ensure_host`), survives reloads; logs `/var/log/supervisor/worldward.log`. Set `WORLDWARD_ROOT=/app/fulcrum/WorldWard` to run it in place. The old `codex_332/` and `branches/` engine copies (3.3.2 / 3.3.E) were removed on 2026-11-28; their history stays in git.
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
  - PAUSED by user to save to GitHub; Claude may push new work to the repo — re-read the repo/branch before continuing.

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
