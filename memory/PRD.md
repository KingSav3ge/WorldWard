# WorldWard (formerly IRGS app) — PRD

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

## User choices
- Engine move first, then Stripe.
- Stripe: user's OWN existing Stripe account (Flow B: key via the secure secrets card, never in chat); scope = campaign purchases, narrator subscription, invoices/receipts, player billing page, Creator payouts via Connect with an 80/20 creator/platform split; tax: "Stripe handles all tax" (NOTE: Stripe-managed tax is not available together with Connect payouts — confirm the fallback "Stripe calculates tax" with the user).
- Payments PayPal/Paystack/Razorpay and ElevenLabs stay SIMULATED until keys are given.
- Preview only; no external deployment.

## Backlog
- P0: Stripe (Payments + Billing + Connect + Invoicing) per the choices above.
- P1: Phase 2 integrations — AI video moments, richer voices, more image models, newer Emergent sign-in.
- P1: mobile nav overflow (390px) needs a menu.
- P2: Creator / World Builder preview using engine authoring contracts; 3.5.1 content; Marketplace; admin AI-network console.
