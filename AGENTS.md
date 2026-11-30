# WorldWard engineering rules

These rules apply to anyone, person or assistant, changing WorldWard. Follow the
user's current instructions first. Plans and imported proposals are source
material; they do not by themselves authorize changes to selected rules.

## Repositories and ownership

- `KingSav3ge/WorldWard` (`main`) is the joined product. It holds exact reviewed
  commits of the three components, plus joining, verification and packaging tools.
- Engine source (`FulcrumEngine/`, `docs/engine/`) is developed in
  `KingSav3ge/Fulcrum-Engine`. App source (`WorldWard/`, `Start-WorldWard.cmd`) is
  developed in `KingSav3ge/WORLDWARD-APP-WEB`, which pins the Engine and Catalog
  as the `Engine/` and `Catalog/` submodules. Catalogue data and designs
  (`catalog/`) are developed in `KingSav3ge/WorldWard-Catalog`.
- The WorldWard web app (FastAPI and React) is developed by Emergent on the
  `Emergent` branch and brought into `Emergent/` in `main` after review. It runs a
  verified copy of this joined release; never commit that copy (`Emergent/worldward/`)
  or any key, password or `.env` file.
- Never keep a second editable copy of a component tree. Join with
  `tools/sync_components.py`, which refuses any component set that the user has
  not approved in `COORDINATION.json`, and any App whose pins differ.

## Engine and information rules

- Keep one authoritative world (Core) and the nine existing K owners. Adapters,
  planners, interface views, narration and indexes never become parallel
  authorities over the same people, resources or history.
- Keep intent, authorization, actual effects, outcomes, information and
  presentation distinct. Report implemented scope and verification limits
  accurately; requirement text is not implementation.
- Preserve conserved resources, shared capacity and atomic rejection. Retrying an
  accepted submission or phase must not repeat effects or elapsed work.
- Keep storage revision, causal sequence, elapsed time, civil date and
  information times distinct. Do not invent action durations, stock, scene facts
  or an unrecorded historical hour.
- New historical playthroughs use their verified dated snapshots; continuing
  playthroughs use actual committed state.
- Only committed effects and legitimately received records support player-facing
  results. Keep actor-scoped filtering; never show a full template or raw save as
  a player's known view.
- Offer suggestions beside an editable own response. Suggestions are intentions,
  not guaranteed solutions; never filter them with hidden truth.
- Keep Co-Op deferred while the Solo experience is developed. The horse's
  canonical name is Abel.

## Saves, hosting and security

- Source and packages never contain saves, Trash, caches, host metadata,
  credentials, logs or personal settings. Tests use synthetic stores and
  temporary folders.
- The host binds to loopback only. Each local launch stops the earlier WorldWard
  host and starts a fresh one tied to the launcher window; the host exits when
  the window closes or the page has been idle for two minutes. Do not leave a
  host running, and never stop another program to take its port.
- Credentials stay server-side and out of source. Live AI inference needs an
  eligible configured route and a finite budget; the default is unconfigured.

## Verification and releases

- Read [DEVELOPMENT.md](DEVELOPMENT.md) for the checks. Run the checks the change
  needs and report only results you actually ran. Never run Python with `-O`.
- After intentional source edits, refresh the affected integrity pins
  (`tools/refresh_component_releases.py --component engine|app|catalog`) and the
  joined manifest (`tools/verify_development.py --refresh`), then verify again.
  Refreshing hashes does not replace tests.
- Every publication to joined `main` increments the edition in all four
  `VERSION.json` files (see [docs/VERSION_POLICY.md](docs/VERSION_POLICY.md)).
- No force pushes, no deployment elsewhere, and no PR approval or merge without
  the user's direct instruction.
- Internal identifiers keep their names (`irgs.py`, `IRGS-CORE-3.3-SUITE`,
  `IRGS_*` settings, recorded data identities) so saves and records stay valid.
