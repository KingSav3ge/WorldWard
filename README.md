# WorldWard web app (Emergent)

The WorldWard web app: accounts, the Library, play through the official Fulcrum
Engine host, the store, gifts, refunds and the Narrator Plan. It is a FastAPI
backend (`backend/`) with MongoDB and a React frontend (`frontend/`), built with
the Emergent platform.

## Where it is developed

Emergent works on, and deploys from, the `Emergent` branch of this repository,
where this folder's contents sit at the root (`/app`). This `Emergent/` folder in
`main` holds the same source, brought in from that branch after review.

## The engine it runs

Gameplay comes only from the official WorldWard host. The app runs a verified copy
of a joined WorldWard release in `worldward/` (not committed in `main`):

```bash
python3 -B Emergent/scripts/vendor_fulcrum.py /path/to/clean/WorldWard/checkout
sh Emergent/scripts/setup_worldward.sh
```

`VENDOR.json` pins the source commits and a SHA-256 for every file; the host checks
them at start. On Emergent, `scripts/refresh_worldward.sh` stages the newest
`main`, verifies and trial-starts it, and swaps it in only when it works.

## Configuration

Secrets (database, Stripe and other keys, `ADMIN_USERNAME`, `ADMIN_PASSWORD`) come
from `backend/.env` or the environment and are never committed. Tests read the
admin login from the environment and skip without it. Project notes are in
`memory/PRD.md`; plans in `plan/`.
