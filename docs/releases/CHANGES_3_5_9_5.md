# WorldWard 3.5.9.5 Pre-Alpha: newcomers get help first

The user's migration rule of 2 December 2026. Regions are opt-in, so play is
unchanged.

## Engine

- **Newcomers get help first (`region-settle-3`).** A household that has just
  moved into a settlement isn't counted towards moving on again during its first
  days there (`newcomers.grace_days` in `data/region_settlement.json`). That
  keeps hungry families from being pushed from place to place.
- **The new default.** Settlements founded in a region now use
  `region-settle-3`. Settlements already founded keep their own profile, and
  `region-settle-2` stays available.

## Coordinator's check

The whole duchy with carriers, for one year: 22 settlements, 4,527 people,
86 deaths. Poor households are short of food on 4.3% of days overall, but up to
24% in the smallest places. Those results are about the same as in 3.5.9.4, so
the rule doesn't by itself fix the small-hamlet shortfall.

## Checks

- Engine: the full test suite.
- App: unit suite and 168 interface checks.
- Catalog: verification passed.
- Four browser qualifiers, run from a fresh clone.
