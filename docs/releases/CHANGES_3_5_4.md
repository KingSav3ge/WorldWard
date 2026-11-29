# WorldWard 3.5.4 Pre-Alpha: professional layout

## Folders

| Before | Now |
| --- | --- |
| `fulcrum/` (earlier `IRGS_3_3/`) | `FulcrumEngine/`: the Fulcrum Engine |
| `app/` (earlier `IRGS_Web/`) | `WorldWard/`: the WorldWard app |
| `Start-IRGS.cmd` | `Start-WorldWard.cmd` |
| `claude_artifact/` | `tools/claude_artifact/` |
| `engine/*.md`, `engine/Core/` | `docs/engine/` |

The top level now holds only `FulcrumEngine/`, `WorldWard/`, `catalog/`, `docs/`,
`tools/`, the launcher and the release files.

## Removed from main

Development records are removed from the current tree; Git history keeps them:
`provenance/`, Engine design/qualification/reference records, `docs/history/`,
`docs/validation/` (the Alpha acceptance criteria and 5.0 target move to `docs/`),
completed handoff and adoption notes, old result folders, and one-off build,
qualification and inspection scripts. Links to removed records are now plain text.

## Tests

Each component keeps one test folder: `FulcrumEngine/tests/`, `WorldWard/tests/`
and `tools/tests/`.

## Updating an existing copy

Saves and settings move automatically from `app/` or `IRGS_Web/` into `WorldWard/`
on first launch. After updating, the old folders (`app`, `fulcrum`, `engine`,
`provenance`, `IRGS_3_3`, `IRGS_Web`, `claude_artifact`) can be deleted. Launch with
`Start-WorldWard.cmd`.

Internal identifiers (`irgs.py`, `IRGS-CORE-3.3-SUITE`, `IRGS_*` settings, recorded
data identities) are unchanged, so saves and records stay valid. Gameplay is
unchanged from 3.5.3.
