# WorldWard 3.5.9 Pre-Alpha: living-world engine foundations

This release brings in the engine work for a living world. None of it changes
play yet: the Rise scenarios still run on their existing rules. The new systems
run in the engine's tests and the stress tool (`tools/stress_people.py`), and
will be connected to play in later releases. Full design and every decision:
`docs/engine/LIVING_WORLD_DESIGN.md`; who builds what next:
`docs/engine/NEEDS_LIST.md`.

## What the engine now has

- **Real quantities:** goods are counted in grams, millilitres or pieces, with
  decimals for display. Every move is recorded, so stock is never created or
  lost by accident.
- **Foods:** grains, pulses, vegetables, dairy, meat and more, each with
  calories, food group and spoilage rate. People eat mixed meals.
- **Money and barter:** coinage to suit the setting (medieval English pennies,
  Roman, or fantasy), a weekly market, and barter by equal value, not quantity.
- **Production:** seeds and sowing, harvests, crafts with recipes, tool wear
  and repair.
- **Livestock:** feeding, milk, eggs, wool, breeding, hay-making and slaughter.
- **People:** households, kin, friendships, routines and jobs; stats, skills
  and traits that change how well people work; births, deaths and marriages.
- **Buildings:** homes of different standards, shops, workplaces, roads by
  quality, and construction from real materials and labour.
- **Institutions:** a headman, then a village chief with a council of 3, then
  a mayor with a larger council, which meets monthly and decides repairs,
  building and the tithe.
- **Work and saves:** a labour market with wages, community workdays, and
  compact saves (a year of 80 households is under 1 MB).
- **Chance:** uncertain events use replayable draws, so outcomes can't be rerolled.

## Known issues (handed to the Project chat)

- A famine without a trader is harsher than intended.
- The treasury collects almost nothing.
- Construction is slow, and trade chains are thin.
- The healer, teacher and constable don't yet have any effect.

## Web app

Emergent's work order now lists the parts of the wider plan Emergent will build
(`Emergent/plan/WORLDWARD_ALPHA_WORK_ORDER.md`).

## Checks

- Engine: 944 tests.
- App: unit suite and 168 interface checks.
- Four browser qualifiers, run from a fresh clone.
