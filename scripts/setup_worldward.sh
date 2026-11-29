#!/bin/sh
# Place the vendored WorldWard Fulcrum Engine host (worldward/, pinned in VENDOR.json)
# where the backend runs it. No network clone: the engine is part of this codebase.
set -e
APP_DIR="$(cd "$(dirname "$0")/.." && pwd)"
VENDOR="$APP_DIR/worldward"
DEST="${WORLDWARD_ROOT:-$VENDOR}"
if [ ! -f "$VENDOR/VENDOR.json" ]; then
  echo "Missing vendored engine at $VENDOR. Run scripts/vendor_fulcrum.py." >&2
  exit 1
fi
cp "$APP_DIR/scripts/worldward_host.py" "$VENDOR/emergent_host.py"
if [ "$(cd "$DEST" 2>/dev/null && pwd)" != "$VENDOR" ]; then
  # An older setup may point WORLDWARD_ROOT at a separate copy. Refresh it from the
  # vendored tree when the pinned version differs. Saves live elsewhere (WORLDWARD_SAVES).
  if ! cmp -s "$VENDOR/VENDOR.json" "$DEST/VENDOR.json" 2>/dev/null; then
    if [ -e "$DEST" ] && [ ! -f "$DEST/WorldWard/server.py" ] && [ ! -f "$DEST/app/server.py" ] && [ ! -f "$DEST/IRGS_Web/server.py" ]; then
      echo "Refusing to replace $DEST: it is not a WorldWard host folder." >&2
      exit 1
    fi
    rm -rf "$DEST"
    mkdir -p "$(dirname "$DEST")"
    cp -a "$VENDOR" "$DEST"
  fi
  cp "$APP_DIR/scripts/worldward_host.py" "$DEST/emergent_host.py"
fi
