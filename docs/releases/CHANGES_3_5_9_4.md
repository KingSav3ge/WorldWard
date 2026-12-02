# WorldWard 3.5.9.4 Pre-Alpha: regions, contests and feast days

Three Project branches go in together. Every new rule is opt-in, so play is
unchanged. Earlier profiles give identical results: the `trade-1` village from
3.5.9.2 still ends its three years with exactly 173,359 coins. Full design and
every decision: `docs/engine/LIVING_WORLD_DESIGN.md` and
`docs/engine/EMPTY_REGION_CONTRACT.md`.

## Regions first (the user's order, 2 December 2026)

- **R1, the empty region (`region-1`).** Five region sizes, from dale to duchy,
  chosen by the user. Each has land cover with real areas, resources, rivers,
  plants and wildlife on trails, and weather with good and bad years. Generated
  from a seed and replayable. Every size settles in a 10-year empty run.
- **R2, what a region can support.** For example, a duchy of 14,400 km² supports
  roughly 380,000 to 860,000 people as found, depending on its land. Food is
  always the limit. Under the user's founding rule, it can hold about 430 to 450
  settlements.
- **R3, a settlement in its region (`region-settle-1`, `region-settle-2`).**
  - It chooses its site.
  - Its fields, pasture, timber, stone and thatch come from the land within
    reach, not from unlimited stock.
  - Harvests follow the region's weather.
  - Home plots now depend on circumstances (`plots-2`, the user's rule), and
    the settlement farm pays from its own purse.
- **R4, the whole duchy (`carrier-1`).**
  - 22 settlements, at least 5 km apart, with roads and carriers trading
    between them.
  - Migration.
  - The leader rule: a settlement two size levels ahead of every other leads.
- **Speed and detail by distance.** Settlements run side by side, and those far
  from the player run as daily summaries.
- **R5 groundwork.** The player's grant within the region's cap, on a lawful
  site.

## Contests and free text

- **How deadly contests are (U2):** the user chose "Grounded", and the four
  free-text rule choices F1 to F4, option 1 each. They can be switched in data.
- **The free-text engine design (C6.3):** splitting what the player attempts
  from what they hope happens, ready to connect when Rise moves onto the
  living world.

## Feast days (`feast-1`, adopted by the user)

8 English feast days. Bakers take orders for meat pies, apple pies and honey
cakes and bake them for the day. In an 80-household year:

- 405 kg of meat pies, 281 kg of honey cakes and 31 kg of apple pies were baked;
- 744 orders were taken, and 199 were refunded when they couldn't be filled.

## Coordinator's checks (one seed each)

- **A large village in its region (482 people, 3 years):**
  - 36 deaths;
  - coin grows from 99,060 to 150,236;
  - poor households short of food on 3.2%, 6.5% and 7.9% of days, rising each
    year;
  - a healer's cottage and a shepherd's hut built.
- **The same village in a bad dry year (harvest 61%):** 7 deaths, with poor
  households short on 3.5% of days. Bad years are now mild rather than hard.
- **The whole duchy (22 settlements, 4,527 people, 1 year, 337 s):**
  - 84 deaths;
  - coin up 29%;
  - poor households short on 4.3% of days overall, but up to 24% in the
    smallest hamlets;
  - no leader yet.

## Checks

- Engine: 1,092 tests.
- App: unit suite and 168 interface checks.
- Catalog: verification passed.
- Four browser qualifiers, run from a fresh clone.
