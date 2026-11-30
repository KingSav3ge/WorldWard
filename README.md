# WorldWard

WorldWard is a historical and fictional world simulation played as a story. It is
developed by **T!DEMARCH Studios** and runs on the **Fulcrum Engine**.

Edition **3.5.4 Pre-Alpha** (see `VERSION.json`). Functional Alpha (target 5.0) is
not yet qualified; see [docs/TARGET_5_0.md](docs/TARGET_5_0.md).

## Play on Windows

Double-click **`Start-WorldWard.cmd`**. It starts a private host on this computer
(`127.0.0.1` only) and opens WorldWard in your browser. Each launch stops any
earlier WorldWard host and starts a fresh one; closing the WorldWard window, or
leaving the page closed for two minutes, ends the host. No host is left running.

The Windows package includes Python. From a source checkout, install Python 3.12
or newer, or run `tools\fetch_windows_python.cmd` once.

## Run from source (any platform)

```bash
python3 -B WorldWard/server.py --port 8765
```

Then open <http://127.0.0.1:8765/>. Saves are kept in `WorldWard/saves/`, which is
never part of the source or any package.

## Layout

| Folder | Contents | Developed in |
| --- | --- | --- |
| `FulcrumEngine/` | The Fulcrum Engine: Core runtime, world data, campaigns, tests | [Fulcrum-Engine](https://github.com/KingSav3ge/Fulcrum-Engine) |
| `WorldWard/` | The WorldWard app: local host, interface, saves, tests | [WORLDWARD-APP-WEB](https://github.com/KingSav3ge/WORLDWARD-APP-WEB) |
| `catalog/` | Campaign catalogue data and designs | [WorldWard-Catalog](https://github.com/KingSav3ge/WorldWard-Catalog) |
| `Emergent/` | The WorldWard web app (FastAPI and React): accounts, Library, store | the `Emergent` branch of this repository |
| `docs/` | Plans, policies, engine API documents (`docs/engine/`) and release notes | this repository and the Engine |
| `tools/` | Joining, verification, packaging and browser qualification | this repository |

This repository joins exact, reviewed commits of the three component
repositories (recorded in `COMPONENTS.json` and `COORDINATION.json`). Change
component source in its own repository, then join it here.

## More

- [DEVELOPMENT.md](DEVELOPMENT.md): checks, packaging and how a release is joined.
- [AGENTS.md](AGENTS.md): standing engineering rules for contributors and assistants.
- [docs/releases/](docs/releases/): release notes, newest last.
- [docs/VERSION_POLICY.md](docs/VERSION_POLICY.md): how editions are numbered.

Internal identifiers keep their established names (for example the `irgs.py`
command, `IRGS_*` settings and recorded data identities), so existing saves and
records stay valid.
