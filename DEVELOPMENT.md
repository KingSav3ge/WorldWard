# Developing WorldWard

Python 3.12 or newer and Node.js (for the interface checks) are required. Browser
qualifiers also need Playwright with Chromium. Run every command from the
repository root.

## Checks

```bash
python3 -B tools/verify_development.py
python3 -B -m unittest discover -s FulcrumEngine/tests
python3 -B -m unittest discover -s WorldWard/tests
node WorldWard/tests/test_gameplay_ui.js
node WorldWard/tests/test_responses.js
python3 -B -m unittest discover -s tools/tests
```

`verify_development.py` checks every source file against `DEVELOPMENT_MANIFEST.json`
and the Engine, App and Catalog integrity pins. The browser qualifiers in `tools/`
(`qualify_*.js`) drive the real interface against a temporary host, for example:

```bash
node tools/qualify_story_flow.js
```

## Joining a release

1. Develop and test each component in its own repository, then push it.
2. With the user's approval, record each exact component commit in
   `COORDINATION.json` (`reviews.engine`, `reviews.app`, `reviews.catalog`).
3. Preview, then apply, the join:

   ```bash
   python3 -B tools/sync_components.py --engine ../Fulcrum-Engine --app ../WORLDWARD-APP-WEB --catalog ../WorldWard-Catalog
   python3 -B tools/sync_components.py --engine ../Fulcrum-Engine --app ../WORLDWARD-APP-WEB --catalog ../WorldWard-Catalog --apply
   ```

4. Increment `VERSION.json`, add release notes under `docs/releases/`, refresh the
   manifest with `python3 -B tools/verify_development.py --refresh`, and run all
   checks above.

`tools/watch_component_qa.py` and `tools/qa_irgs.py` can test a candidate set of
published component commits in a disposable assembly, keeping reports outside the
source tree.

## Packages

```bash
python3 -B tools/package_development.py
python3 -B tools/package_windows.py
python3 -B tools/smoke_development.py
```

The development package holds exactly the verified manifest. The Windows package
adds the pinned official CPython for Windows in `runtime/python`, so players need
no separate Python install. `tools/build_claude_artifact.py` builds the in-browser
edition (Pyodide) from `tools/claude_artifact/`. Write packages outside the
checkout; none contains saves or settings.
