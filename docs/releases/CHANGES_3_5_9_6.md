# WorldWard 3.5.9.6 Pre-Alpha: Rise on the living duchy (engine)

Rise now runs on the living world in the engine. Neither app shows it yet, so
play in the apps is unchanged. Design: `docs/engine/LIVING_WORLD_DESIGN.md`.
Interface for the apps: `docs/engine/RISE_WORLD_API.md`.

## Rise on the living duchy (`rise-world-1`, provisional)

- **The world:** the first duchy, with its city of 2,500 people and every
  settlement living. Greywater Reach is a hamlet where Steward Elin, Oren, Mira
  and Bram live beside about 80 generated neighbours.
- **The start:** the player's household founds a place on a lawful grant near
  the Reach (adopted by the user), alone, with a brother, or with a spouse and
  child. It begins with about 30 days of grain for two adults, seed, a small
  field, tools and a hovel to build. Those amounts are Claude's, for review.
- **Commands:**
  - wait (hours, days, or until something happens);
  - free-text actions (Grounded contests);
  - walking to another settlement by road;
  - asking a council for help, which it votes on;
  - following or pausing the household routine.
- **Behind the commands:**
  - each command runs once, and a failed one changes nothing;
  - games replay exactly;
  - saves are gzipped.
- **Views:** limited to what the founder saw or was told: what happened, the
  household, the people present, the map, the carrier's goods and the local
  council.

## The duchy over many years

- **A 25-year run** (`tools/duchy_years.py`) found:
  - hunger deaths after waves of newcomers;
  - hamlet buildings falling to ruin;
  - constant moving between settlements.
- **Fixes, as opt-in rule versions** (`region-settle-4`, `carrier-2`,
  `trade-2`), with the user's choices of 2 December 2026:
  - movers take their animals and seed, and get land;
  - the city eats village grain, and outside food is limited;
  - outside prices fall as hubs sell more;
  - overflow founds new hamlets;
  - each household pays 1 farthing a month for hamlet buildings;
  - councils sponsor new settlements;
  - the Duke's court orders foundings, and the largest settlement's council
    votes on each one.
- **The rerun on these rules** (stopped after 2 years at the user's request): no
  hunger deaths. Poor households were short of food on 3.8% of days in year 1
  and 9.8% in year 2.

## Coordinator's checks

- **Short game:** a family game starts in 5 seconds, and a day takes about a
  second. Walking to the Reach and asking its council for help both work.
- **Open:** everyday free text such as "I gather firewood" is accepted, but no
  action is recognised in it. The everyday verbs still need adding.

## Checks

- Engine: 1,119 tests.
- App: unit suite and 168 interface checks.
- Catalog: verification passed.
- Four browser qualifiers, run from a fresh clone.
