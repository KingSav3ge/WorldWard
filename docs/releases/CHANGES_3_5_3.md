# WorldWard 3.5.3 Pre-Alpha

Joined on 29 November 2026 from user-approved exact commits: Engine
2563f9a2f84d06b3df7fbc03184a77455eb1f7a5, App
8326f20882bf4d11a454bf58882805607e1460a9, Catalog
cb02e47d011e2de38b136b767279efda728e4b9a.

## Cleaner structure

| Before | Now |
| --- | --- |
| `IRGS_3_3/` | `fulcrum/` (Fulcrum Engine) |
| `IRGS_Web/` | `app/` (host and interface) |
| `IRGS_Catalog/` | `catalog/` (campaign catalogue) |
| about 90 dated files at the top level | `docs/` (`history/`, `validation/`, `releases/`) |
| package folder `IRGS_Development/` | `WorldWard/` |

Recorded identities inside data, schemas, saves and evidence keep their
original names (for example `IRGS_Catalog/design/...` source records), so
existing saves, fixtures and hashes stay valid. Saves and settings left in an
old `IRGS_Web` folder by a git update move to `app/` once, without overwriting.

## The host ends with WorldWard

- Every launch stops an earlier WorldWard host (only a process running
  `server.py` that answers as WorldWard) and starts a fresh one.
- The host runs in the launcher's window: closing the window ends it.
- It also ends itself about two minutes after the last WorldWard tab closes;
  open pages check in every 20 seconds and say how to restart if it stopped.

Not executed on Windows: the launcher changes are untested on a real Windows
machine. All twelve functional Alpha gates remain unqualified.
