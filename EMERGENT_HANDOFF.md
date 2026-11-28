# Handoff for directed App development in Emergent

Written 28 November 2026 for continuing WorldWard App development in Emergent.
WorldWard is a T!DEMARCH Studios product powered by Fulcrum Engine; IRGS is the
internal initiative and remains in technical paths, schemas and saves.

## Where the code is

Work from these branches until the pull requests below are merged. Merge in this
order, with ordinary merge commits (not squash): the App and WorldWard record
exact Engine and App commit IDs, and squashing breaks them.

| Order | Repository | Branch head | Pull request |
| --- | --- | --- | --- |
| 1 | KingSav3ge/Fulcrum-Engine | `4b94ec7` | Fulcrum-Engine#3 |
| 2 | KingSav3ge/WORLDWARD-APP-WEB | `e1c8275` (pins Engine `4b94ec7`) | WORLDWARD-APP-WEB#7 |
| 3 | KingSav3ge/WorldWard | this branch | the PR carrying this file |
| — | KingSav3ge/WorldWard-Catalog | `7ef54ab` (unchanged) | none |

All four use branch `claude/laughing-brown-pkbs04`. `main` in every repository is
still the 3.4.9 Pre-Alpha state until these merge.

## What changed since 3.4.9

- **Edition 3.5.0 Pre-Alpha** (joined on the WorldWard branch; see
  `CHANGES_3_5_0.md`). All twelve Alpha gates remain unqualified.
- **Rise needs profile `rise-needs-1`** (optional at Rise setup): hunger,
  fatigue, Steward Elin's finite grain relief and its footpath-upkeep
  obligation. Rules: `engine/NEEDS_AND_RELIEF_RULES.md`. New actions:
  `feed_household`, `rest`, `request_relief`, `path_upkeep`.
- **Quay opening `quay-deadline-v1`**: a 180-second delivery deadline that
  closes delivery when missed. The three existing quay openings are unchanged.
- **Windows launcher** looks for a working Python 3.12+ (`python`, `python3`,
  `py -3`). Not yet executed on Windows.
- **Claude artifact build** (`claude_artifact/`, `tools/build_claude_artifact.py`):
  a private claude.ai page that runs the unchanged host and Engine in Pyodide,
  saves to the player's Claude account and can ask Claude for action proposals.

## Rules to keep (from AGENTS.md and the work orders)

- The Emergent visual design is the preferred interface, **ported onto the
  canonical Solo host** (`IRGS_Web/server.py` with the pinned Engine). Do not
  activate Emergent's alternate Mongo simulation, and do not replace selected
  mechanics with its timing, condition or narration rules.
- The App presents and requests; the Engine decides. Keep one authoritative
  Core, the nine existing K owners and the six Directors. Actor-scoped
  information, conserved stock and time, atomic rejection, immutable original
  results and save compatibility must hold.
- Every action is a listed, reviewed attempt the player explicitly confirms.
  Ordinary speech is received testimony; an offer is not consent or transfer.
  AI output may only propose a listed action for review; it never commits.
- Component ownership: Engine work in Fulcrum-Engine, interface and host work in
  WORLDWARD-APP-WEB (`IRGS_Web/`), campaign data in WorldWard-Catalog. WorldWard
  joins exact reviewed commits; every joined `main` publication increments the
  edition (next after 3.5.0 is 3.5.1).
- Preserve technical paths, schema and fixture IDs, original archives, saves
  and settings. Never commit keys, saves or personal configuration.
- No external deployment. The earlier Vercel source-transfer denial stands; do
  not retry it or route around it through another host.

## Running and checking the App

```bash
git clone --recurse-submodules -b claude/laughing-brown-pkbs04 https://github.com/KingSav3ge/WORLDWARD-APP-WEB.git
cd WORLDWARD-APP-WEB
python -B tools/verify_components.py --component app
python -B IRGS_Web/server.py --port 8766
```

Python 3.12+ with the standard library only; the host binds to loopback. Before
proposing an App change, run:

```bash
python -B -m unittest discover -s IRGS_Web/tests
```

```bash
node IRGS_Web/tests/test_gameplay_ui.js
```

```bash
python -B tools/refresh_component_releases.py --component app
```

Expected on Linux: 288 tests run, 281 pass, 7 Windows-only launcher skips; 168
interface checks pass. The last command refreshes App integrity pins after
intentional edits.

## Open App work worth directing next

- Creator preview does not yet offer `needs_profile` or `quay-deadline-v1`.
- The home screen still says "Your world, kept on this device", which is wrong
  in the Claude artifact build (saves go to the Claude account there).
- Gate A4-G11 needs a native Windows clean-package launch and usability checks.
- Gate A4-G08 needs a protected provider route with a finite budget before any
  live AI evaluation; the Claude artifact route is personal play, not evidence.
