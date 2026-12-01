# WorldWard 3.5.8 Pre-Alpha: Oren's own day, foraging, and a work order

## New Rise rules: `rise-needs-3` (opt-in)

Chosen by the user on 1 December 2026; full text in
`docs/engine/NEEDS_AND_RELIEF_RULES.md`. Games using earlier profiles are unchanged.

- **Forage:** 1 hour at the clearing, possible while hungry, finds a portion from
  a finite wild store of 6. This ends the old deadlock: hungry, no grain, owing
  upkeep, with nothing able to change it.
- **Oren lives his own day:** he eats from his own stock (24 portions), works on
  his repair 4 hours a day, rests overnight, and finishes the repair on day 3.
- **Oren offers help:** after your household goes short, if he can spare it, he
  offers 2 grain for 2 hours of work on his repair. Accept, decline, then work
  it off at the commons; your work also advances his repair.
- **Oren remembers:** if an accepted deal lapses unworked after 24 hours, he makes
  no more offers and won't move to your camp until the work is done.

Choose it in Rise setup as "Needs, steward, ford, foraging and Oren's own day and
offers".

## Web app work order

`Emergent/plan/WORLDWARD_ALPHA_WORK_ORDER.md` gives Emergent the next tasks:

- Add `rise-needs-3` to the web app.
- Make AI narration Alpha-grade: budget caps, a grounding check, failure handling
  and an evaluation set.
- Add an automated multi-day play journey.
- Fix six open billing and sharing issues.

## Checks

- Engine: 843 tests, including 8 new ones.
- App: 291 tests, including an HTTP test that plays foraging and Oren's offer.
- 168 interface checks and four browser qualifiers, run from a fresh clone.
