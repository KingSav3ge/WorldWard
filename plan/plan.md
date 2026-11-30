# WorldWard: move to the latest main and adopt Claude's handoff

The WorldWard app keeps its accounts, Library, play surface, Chronicle, Store, Stripe payments, gifts, refunds, creator payouts and animated moments. Its game engine is replaced with the newest official WorldWard release from the `main` branch, and the app is brought in line with the new work Claude has written for Emergent.

## Who it's for
- The owner (T!DEMARCH Studios), who develops and plays WorldWard in the Emergent preview.
- Invited testers, who sign in to the preview to try the newest engine.
- Creators, who are paid through Stripe for store items assigned to them.

## Core features and experience
- **Newest engine from main.** The app runs the latest WorldWard release from `KingSav3ge/WorldWard` main, and it picks up the newest main every time the app restarts. The app's screen shows the engine edition it is running.
- **Claude's handoff is the guide.** The handoff notes in the repository decide what changes in the app. Examples include new playable starts, new actions or rules, new setup choices, and any wording or labels the engine requires. Existing screens adapt to show them. The engine still makes every game decision; the app adds no rules of its own.
- **Fresh start.** All existing test campaigns, their results, narrations, paintings, clips and storybook links are cleared. Play starts again on the new version.
- **Everything else stays.** Accounts, the Library with concepts and wishlist, Quick/Guided/Detailed setup, review-before-confirm play, AI narration and suggestions, read-aloud, painting, animated moments, the Chronicle, storybooks, the Store, Stripe checkout, the Narrator Plan, Billing, gifts, refunds, creator payouts with statements, and the mobile menu.
- **Fixes from the last test round:**
  - A partial refund stays marked "partially refunded" when Stripe confirms it.
  - Partially refunded purchases still appear on the Billing page.
  - A gifted Narrator Plan is labelled as a gift, not "simulated".
  - When a friend who already pays for the Narrator Plan claims a gifted plan, the gift months start after their paid period ends.

## User flow
1. Sign in. The Library shows the starts the new engine offers.
2. Pick a start and choose Quick, Guided or Detailed setup. Review the start the engine describes, then confirm it.
3. Play by picking listed actions or asking AI for a suggestion. Review each attempt, then confirm or withdraw it.
4. Read the engine's result, with optional AI narration, read-aloud, a painting or an animated clip.
5. Manage campaigns, read the Chronicle, or share a storybook.
6. Buy, gift or subscribe in the Store. Manage payments on the Billing page; creators manage payouts on the Creator page.

## UI/UX feel
- The "Oxblood & Bone" ledger look stays, along with the genre skins. Any new start gets a fitting existing skin.
- Engine facts, AI narration, testimony and proposed offers stay clearly labelled and separate.
- Reviewing an attempt is always a calm, explicit step before anything is committed.

## Implementation phases
**Phase 1 (built now)**
- Pull the latest WorldWard main and follow its Emergent handoff notes.
- Run the new engine as the only source of game decisions, refreshing to the newest main on each restart.
- Adapt the Library, setup, play, Chronicle and storybook to whatever the new release adds or changes.
- Clear all old test campaigns and their media.
- Fix the four refund and gift issues listed above.
- Re-test the whole app on the new engine.

**Phase 2**
- Richer narrator voices, more image-model choices and the upgrade to the newer Emergent sign-in.
- Take live payments once Stripe activates the account, with Stripe calculating tax at checkout.

**Phase 3**
- A Creator Workshop / World Builder using the engine's authoring tools, so creators can publish campaigns and be paid automatically.
- Marketplace and the admin AI-network console.

## Assumptions
- `KingSav3ge/WorldWard` main is the single source of truth. If the handoff notes conflict with how the app works today, the handoff notes win, except for accounts, payments and privacy.
- Always pulling the newest main means an untested engine change can reach the preview after a restart. If the newest main fails its own integrity checks at startup, the app keeps running the last version that started correctly and says so on screen.
- Clearing campaigns also removes their narrations, paintings, clips and shared storybook links. Accounts, purchases, gifts, wishlists and creator settings are kept.
- Stripe stays in test mode in the preview, with your live key saved for publishing. Tax calculation stays off until Stripe Tax is set up in your Stripe Dashboard.
- PayPal, Paystack, Razorpay and ElevenLabs stay simulated.
- Nothing is written back to the WorldWard repositories and nothing is published outside the preview.
