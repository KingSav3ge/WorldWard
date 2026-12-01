# WorldWard Alpha work order for the web app (Emergent)

Written 1 December 2026 by Claude for Emergent. WorldWard is at 3.5.7 Pre-Alpha;
the 5.0 Alpha needs the twelve criteria in WorldWard `docs/ALPHA_4_0_ACCEPTANCE.json`
(A4-G01 to G12). Engine rules come only from the Fulcrum Engine and the user; this
app presents them, narrates committed results and runs the business side.

Work on the `Emergent` branch. When finished, report what you did and the test
report path in `memory/PRD.md`; Claude reviews it and brings it into `main`.

## Ground rules (unchanged)

- Every gameplay outcome comes from the official host (`/api/ww/*` -> engine).
  AI may narrate, suggest and voice; it never decides what happens, what an NPC
  does or what a player knows.
- Never commit keys, passwords or `.env` files. Do not re-add `codex_332/` or
  `branches/`; delete them from the workspace if they are still there.

## 1. Rise rules `rise-needs-3` (engine 3.5.8 and later)

The engine adds a new opt-in Rise needs profile, `rise-needs-3`. The full rules
are in WorldWard `docs/engine/NEEDS_AND_RELIEF_RULES.md`.

- **Forage** (`forage`): 1 hour at the clearing, allowed while hungry, from a
  finite wild store.
- **Oren's offers**: after a household shortfall, Oren may offer 2 grain for 2
  hours of work (`accept_deal`, `decline_deal`, `oren_work` at the commons).
- **Oren remembers**: a deal left unworked for 24 hours lapses; he refuses offers
  and won't move to your camp until the work is done.

Tasks:
- Offer `rise-needs-3` in Rise setup (label: "Needs, steward, ford, foraging and
  Oren's own day and offers") and show the engine's review summary before creation.
- Show the four new actions, and show Oren's offer, deal due time and any lapse
  from the engine's inspection text. Don't compute them in the app.
- Test: create a `rise-needs-3` game, forage, wait for Oren's offer, accept it,
  work it off; and a lapse case.

## 2. AI narration ready for Alpha (A4-G08)

`narrate_result` already narrates committed engine text. Make it Alpha-grade:

- **Budget:** a per-user daily narration cap (free and Narrator Plan tiers) and a
  global daily spend limit, both from settings. Record each call's provider,
  model, tokens and cost in Mongo. When a cap is reached, show the engine text
  with a short notice; never block play.
- **Grounding check:** after narrating, verify that the narration states no
  outcome, item, number, person or place absent from the engine text and
  received scene. Use a small checker (rules plus a cheap model). If it fails,
  discard the narration, keep the engine text and log the case.
- **Failure handling:** for timeouts, provider errors or refusals, fall back to the
  engine text with "Narration unavailable; the result stands as recorded." Retry
  never re-runs the engine action.
- **Evaluation set:** 30 recorded engine results (Rise and 1415) with a written
  pass/fail rubric (faithful, no invented facts, readable). Store it in
  `backend/tests/narration_cases/`, run it on demand, and report the pass rate.
- Remove the unused AI decision helpers `npc_turn` and `jev_decide` from
  `ai_services.py`. Gameplay decisions belong to the engine only.

## 3. A sustained play journey (A4-G10)

- An automated end-to-end journey through `/api/ww/*`:
  - Create a `rise-needs-3` game.
  - Play 3 in-game days: found the camp, build shelter, handle hunger and fatigue,
    take relief, forage, and accept and keep one Oren deal.
  - Save, reload and continue.
- Then the same for a 1415 start: 20 turns.
- Assert:
  - No dead ends: there is always at least one available action.
  - Stock is conserved.
  - The story feed reloads identically.
- Run it after each engine refresh, and keep the latest report in `test_reports/`.

## 4. Open issues from your own review

1. Gift time is rounded down to whole days when added after a paid plan or
   removed by a refund. Keep it in seconds.
2. Narrator Plan subscription refunds aren't picked up from Stripe.
3. A partly refunded purchase can't be refunded again.
4. A shared storybook link still works after its campaign goes to Trash.
5. The simulated checkout and Stripe checkout can overwrite the same plan record.
   Retire the simulated checkout where Stripe is configured.
6. During an engine update, the old host stops before the new one is confirmed.
   Start the new host on a second port, switch over, then stop the old one.

## Not in this order (engine and user decisions)

These need rules the user adopts in the engine first, so leave them alone:
- Resolving open-ended or free-text actions.
- General conflict, and NPC behaviour beyond Elin and Oren.
- New campaigns.

## Your claims in the wider plan (1 December 2026)

The full list is `docs/engine/NEEDS_LIST.md` in the Fulcrum Engine. The web app
(Emergent) owns:

- **Views:** household (people, needs, health, stats and skills, work, stores and
  ledger with decimals, animals), people (relationship, what you know of them),
  map, market (prices, barter by value) and council (offices, minutes,
  petitions).
- **The free-text composer:**
  - The player writes speech and actions.
  - Your AI interpreter turns them into the engine's interpretation format.
  - The engine asks one short question when unclear and confirms risky actions.
    Only the attempt is sent; what the player hopes happens is never treated as
    fact.
  - The engine decides what actually happens, including other characters'
    reactions and interruptions.
  - You write the scene from the result, keeping the player's spoken words as
    written.
- **Narration and voice** for engine-decided NPC speech.
- **The what-happened summary and time controls** in the interface.
- **Onboarding:** a guided first day.
- **Settings:** difficulty, pacing, accessibility.
- **Playtesting** the web app with your test agent after each engine release, with
  a short report of broken flows and confusing moments.
- The items above in this work order.

The engine APIs for the new views, free text and summaries arrive in coming
releases. Build against them as they land, and keep presenting only what the
engine returns.
