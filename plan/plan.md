# WorldWard on the Fulcrum Engine (3.5.0)

The current IRGS app keeps its look, accounts, library, Chronicle and store, but every gameplay decision moves to the official WorldWard Fulcrum Engine (3.5.0 Pre-Alpha). The app presents the engine's choices and results, and AI only narrates and suggests.

## Who it's for
- The owner (T!DEMARCH Studios), who plays and develops WorldWard privately in the Emergent preview.
- Invited testers who sign in to the same preview to try the official engine with the Emergent interface.

## Core features and experience
- **Official engine decides everything.** Every action is a listed attempt. The player reviews it, then confirms or withdraws it. Only the engine's result is recorded. Rejected attempts change nothing.
- **Playable starts come from the engine.** These are the 1415 Hundred Years' War starts (Henry V, John, the observation start, the courier opening and the quay openings, including the new 180-second **quay-deadline** opening) and the fictional **Rise** founding slice.
- **Rise needs profile (new in 3.5.0).** At Rise setup the player can turn on hunger and fatigue, Steward Elin's limited grain relief and its footpath-upkeep duty. This adds four actions: feed household, rest, request relief and path upkeep.
- **Character and start setup.** This keeps Quick / Guided / Detailed creation, mapped onto the engine's own setup choices. The player sees the start-mode review before play begins.
- **Speech and offers.** Speak, Offer, Counteroffer, Accept, Decline and Withdraw appear when the engine allows them. Spoken words are shown as testimony. An offer never counts as consent or a transfer until the engine records one.
- **AI narration and suggestions.** AI rewrites the engine's committed result as readable prose, labelled as narration. It can also suggest one of the listed actions, which the player still reviews. AI never commits or invents an outcome.
- **One continuous story surface.** Entries read from oldest to newest, with the current choices and the editable response form below the newest entry. Drafts survive a reload.
- **Saves.** Saves use the engine's own save and restore, including recovery of the original result after a lost reply. Archive and Trash stay as campaign housekeeping.
- **Chronicle and Storybook.** These are built only from engine-committed results. Share links still work, inside the preview.
- **Library.** It shows the playable starts, the 44 concept previews and the 37 dated Century references, with the wishlist. Concepts are clearly marked as not playable.
- **Kept as they are.** Accounts (Google and email/password, admin login), the store with SIMULATED checkout, voice read-aloud of narration, portrait and scene painting.

## User flow
1. Sign in.
2. In the Library, pick a playable start (a 1415 opening or Rise).
3. Choose Quick, Guided or Detailed setup. For Rise, optionally turn on the needs profile.
4. Review the start and confirm it. The opening scene appears.
5. Pick a listed action, or ask AI for a suggestion. Review the attempt, then confirm or withdraw it.
6. Read the engine's result, with optional AI narration and read-aloud.
7. Save, restore, archive or trash campaigns. Read the Chronicle, or share a Storybook link.

## UI/UX feel
- The current "Oxblood & Bone" ledger look stays, along with the genre skins (manuscript for 1415, and a settlement look for Rise).
- Status labels are always visible: "Engine result", "AI narration", "Testimony", "Proposed (not yet accepted)". Engine fact and AI prose are never mixed.
- Review is always a calm, explicit step before anything is committed.

## Implementation phases
**Phase 1: MVP, built now**
- Run the official Fulcrum Engine 3.5.0 host behind the app as the only source of gameplay decisions.
- Turn off and remove this app's own simulation: its intent and timing rules, Living Characters, Let time pass and the condition rules.
- Connect the Library, setup, play, saves, Chronicle and Storybook to the engine. This includes the Rise needs profile and the quay-deadline opening.
- AI narration of committed results, and AI suggestions limited to listed actions, both clearly labelled.
- Clear all existing campaigns, characters and saves made on the old engine.
- Preview only: no public deployment.

**Phase 2: integrations**
- Stripe checkout (alongside or instead of the simulated providers), AI video moments, richer voices, more image-model choices, and the upgrade to the newer Emergent sign-in.

**Phase 3: growth**
- Creator / World Builder preview using the engine's authoring contracts.
- More engine content as new editions are published, for example 3.5.1.
- Marketplace and admin AI-network console.

## Assumptions
- The engine is pinned to the handoff branch `claude/laughing-brown-pkbs04`: Engine `4b94ec7`, App `e1c8275`, Catalog `7ef54ab`. It moves to `main` once those pull requests merge.
- Only starts the engine actually supports are playable. This app's invented campaigns (Rome, Eldoria, Meridian) are removed from play.
- Living Characters and "Let time pass" are removed, because they are this app's own mechanics. Time passes only through engine actions such as travel, with pause and resume.
- The engine's rules, wording and save format are left unchanged. The app layer adds no new mechanics.
- Accounts, store, wishlist, voice and painting stay on this app's side, because they make no gameplay decisions.
- Painting and voice only use engine-committed text. AI narration and suggestions use the existing Universal Key.
- Each signed-in user's campaigns are private to that user.
- The store stays SIMULATED. Premium flags are kept, but no current playable start is behind a paywall.
- No keys, saves or personal settings are committed to the WorldWard repositories, and nothing is published outside the preview.
