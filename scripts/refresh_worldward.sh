#!/bin/sh
# Refresh the vendored engine (worldward/) from the newest KingSav3ge/WorldWard main.
# The new copy is staged, verified by the official checks and a trial host start, and only
# then swapped in. On any failure the last working copy stays and the reason is recorded.
APP_DIR="$(cd "$(dirname "$0")/.." && pwd)"
DATA="${WORLDWARD_DATA:-/app/worldward_data}"
CHECKOUT="${WORLDWARD_CHECKOUT:-/app/upstream_ww/WorldWard}"
STAGE="$DATA/stage"
STATUS="$DATA/refresh_status.json"
mkdir -p "$DATA"
status() { printf '{"state": "%s", "detail": "%s", "checked_at": "%s"}\n' "$1" "$2" "$(date -u +%Y-%m-%dT%H:%M:%SZ)" > "$STATUS"; }

if [ ! -d "$CHECKOUT/.git" ]; then
  mkdir -p "$(dirname "$CHECKOUT")"
  git clone -q https://github.com/KingSav3ge/WorldWard.git "$CHECKOUT" || { status failed "could not download main"; exit 0; }
fi
cd "$CHECKOUT" || exit 0
git fetch -q origin main && git reset -q --hard origin/main && git clean -qfd || { status failed "could not fetch the newest main"; exit 0; }
HEAD_COMMIT="$(git rev-parse HEAD)"
# Keep the official release notes for the "What's new" note in the Library.
VER="$(python3 -c "import json;print(json.load(open('VERSION.json'))['version'].replace('.', '_'))" 2>/dev/null)"
mkdir -p "$APP_DIR/worldward_notes"
[ -n "$VER" ] && cp "docs/releases/CHANGES_$VER.md" "$APP_DIR/worldward_notes/" 2>/dev/null
CURRENT="$(python3 -c "import json;print(json.load(open('$APP_DIR/worldward/VENDOR.json'))['source_commit'])" 2>/dev/null)"
if [ "$HEAD_COMMIT" = "$CURRENT" ]; then status current "$HEAD_COMMIT"; exit 0; fi

rm -rf "$STAGE" && mkdir -p "$STAGE/scripts"
cp "$APP_DIR/scripts/vendor_fulcrum.py" "$APP_DIR/scripts/worldward_host.py" "$STAGE/scripts/"
# The official checks need Python 3.12+; use a managed interpreter when the system one is older.
PY="$(uv python find '>=3.12' 2>/dev/null || { uv python install -q 3.12 >/dev/null 2>&1 && uv python find '>=3.12'; })"
[ -x "$PY" ] || PY=python3
if ! "$PY" -B "$STAGE/scripts/vendor_fulcrum.py" "$CHECKOUT" > "$DATA/refresh.log" 2>&1; then
  status failed "main $HEAD_COMMIT did not pass its own checks"; exit 0
fi
cp "$APP_DIR/scripts/worldward_host.py" "$STAGE/worldward/emergent_host.py"
TRIAL_PORT=8799
mkdir -p "$STAGE/trial_saves"
cd "$STAGE/worldward" && WORLDWARD_PORT=$TRIAL_PORT WORLDWARD_SAVES="$STAGE/trial_saves" python3 -B emergent_host.py >> "$DATA/refresh.log" 2>&1 &
TRIAL_PID=$!
OK=""
for _ in $(seq 1 60); do
  sleep 2
  if curl -sf -H "Host: 127.0.0.1:$TRIAL_PORT" "http://127.0.0.1:$TRIAL_PORT/api/campaigns" > /dev/null; then OK=1; break; fi
done
kill "$TRIAL_PID" 2>/dev/null
cd "$APP_DIR"
if [ -z "$OK" ]; then status failed "main $HEAD_COMMIT did not start"; exit 0; fi
rm -rf "$DATA/worldward.prev"
mv "$APP_DIR/worldward" "$DATA/worldward.prev" && mv "$STAGE/worldward" "$APP_DIR/worldward"
status updated "$HEAD_COMMIT"
