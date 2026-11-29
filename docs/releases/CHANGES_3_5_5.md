# WorldWard 3.5.5 Pre-Alpha: fixes to 3.5.4

- **Engine runtime restored to main.** In 3.5.4 an ignore rule meant for the
  bundled Windows Python (`runtime/`) also matched `FulcrumEngine/runtime/`, so the
  Engine code was left out of the joined commit and a fresh checkout could not
  start. The rule now applies only to the top-level `/runtime/` folder, and a new
  check (`tools/tests/test_manifest_tracked.py`) fails if any verified source file
  is hidden by an ignore rule. The 3.5.4 Windows package was built from the
  complete tree and was not affected.
- **Pinned source documents restored.** The 3.5.4 link clean-up edited bundled
  campaign source documents whose bytes are hash-pinned, so content-library
  lookups failed. They are restored byte for byte.
- **Old save folders stay ignored.** After an update, saves left under `app/` or
  `IRGS_Web/` stay ignored by Git until WorldWard moves them into `WorldWard/`.

Known, unchanged since at least 3.5.2: the AST content library reports a content
hash mismatch for `AST_Content_Library_v0_5.md`.
