# WorldWard 3.5.1 Pre-Alpha

Joined on 28 November 2026 from user-approved exact commits.

| Component | Commit |
| --- | --- |
| Engine | e7987ad3a688481f1ca16ad1e11306b8b8272b29 |
| App | 44c5c0d4f9bb42e00437d85f96c67b3e91183247 |
| Catalog | 7ef54aba82d292f1a487e0253d8479abdc78dfda (content unchanged; Catalog main carries the 3.5.1 edition bump) |

## Changes

- New optional Rise needs profile `rise-needs-2` (rules in
  `engine/NEEDS_AND_RELIEF_RULES.md`); `rise-needs-1` is unchanged.
  - **Steward inspection (A4-G06):** every 24 hours Steward Elin checks her
    relief records; upkeep owed for more than 48 hours suspends the
    temporary-dwelling right until it is worked.
  - **Ford crossing (A4-G07):** carrying a timber bundle to Elin counts as an
    hour of upkeep when the founder is fed and rested; hungry or tired, the
    bundle is lost and the founder is soaked for an hour.
- Rise setup and the Creator preview offer the needs profiles; Creator drafts
  accept the `quay-deadline-v1` opening.
- The Claude artifact build says saves are kept in the Claude account.

## Known gap (adopted rules, not changed)

A household that lets relief upkeep run long can end hungry with no grain:
it cannot work, cross the ford or get more relief.

All twelve functional Alpha gates remain unqualified; native Windows and
live-provider checks remain outstanding.
