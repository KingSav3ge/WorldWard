# WorldWard 3.5.9.3 Pre-Alpha: research for the needs list and the first region

Codex research packets go into the Catalog. Play is unchanged and the engine is
unchanged. Nothing in these packets is adopted or loaded by the game: they are
evidence, options and draft writing for the user and the engine work to draw on.

## Needs research, second pass (`catalog/research/needs_2026_12_01_v2/`)

- **Research tables** on 21 topics, with sources, confidence, and gaps marked.
- **A review of every number in the engine** at the time.
- **Options for the user:** three stat lists (U1) and three balance targets (U3),
  in `DECISION_OPTIONS_V2.md`.
- **Candidate data files** in the engine's formats, none switched on.
- **Writing:** 25 character cards for Greywater Reach, 41 more historical names,
  78 lines of dialogue, culture and faith notes, and 27 opening passages for the
  eight held Rise families.

**Findings for the engine:**

- The field a household needs ignores the seed kept back: it should be about
  5,800 m², not 4,500.
- Charcoal-making and brewing lose material at the current figures.
- The daily birth chance is rounded down, so births come out below the stated
  yearly rate.
- The age cut-offs for food needs and for jobs differ.

This packet was checked against the engine before 3.5.9.2, so it doesn't cover
`trade-1`.

## Regions-first research for R1 (`catalog/research/regions_first_v1/`)

- **Climate:** 49 monthly averages, used as a comparison only, not the chosen
  climate.
- **Resource constraints:** 11 resources from timber to wild fruit, each with
  sources and the questions still open.
- **Habitat descriptions:** 16 passages for different landscapes.
- **R1 hand-over:** how land cover, resources, weather and wildlife should be
  counted without counting anything twice, and what a region run should report.

It selects no land mix, growth rate or settlement cap; those stay with the
engine work and the user.

## Fix

A Catalog test of sustained ordinary play had been broken since the folder
rename. It now finds its helpers again. It still needs older Engine and App
sources supplied to run.

## Checks

- Catalog: verification passed (411 files).
- App: unit suite and 168 interface checks.
- Four browser qualifiers, run from a fresh clone.
