# Handoff for directed App development in Emergent

Written 28 November 2026 for continuing WorldWard App development in Emergent.
WorldWard is a T!DEMARCH Studios product powered by Fulcrum Engine; IRGS is the
internal initiative and remains in technical paths, schemas and saves.

## Where the code is

`main` in all four repositories is the current state (edition 3.5.3). The
Emergent app vendors the host in `fulcrum/WorldWard` (see its `VENDOR.json`);
refresh it with `python3 scripts/vendor_fulcrum.py /path/to/WorldWard`.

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
  edition (next after 3.5.3 is 3.5.4).
- Preserve technical paths, schema and fixture IDs, original archives, saves
  and settings. Never commit keys, saves or personal configuration.
- No external deployment. The earlier Vercel source-transfer denial stands; do
  not retry it or route around it through another host.

## Running and checking the App

```bash
git clone --recurse-submodules https://github.com/KingSav3ge/WORLDWARD-APP-WEB.git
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

- 3.5.1 adds `rise-needs-2` (steward inspection, ford crossing); see `CHANGES_3_5_1.md`.
- Gate A4-G11 needs a native Windows clean-package launch and usability checks.
- Gate A4-G08 needs a protected provider route with a finite budget before any
  live AI evaluation; the Claude artifact route is personal play, not evidence.
