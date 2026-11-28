#!/bin/sh
# Fetch the official WorldWard joined release (main) when it is missing.
set -e
DEST="${WORLDWARD_ROOT:-/app/upstream_ww/WorldWard}"
if [ ! -f "$DEST/IRGS_Web/server.py" ]; then
  mkdir -p "$(dirname "$DEST")"
  git clone -q --depth 1 https://github.com/KingSav3ge/WorldWard.git "$DEST"
fi
cp /app/scripts/worldward_host.py "$DEST/emergent_host.py"
