"""Run the vendored official WorldWard host (Fulcrum Engine) on loopback with a persistent save folder.

The vendored tree (fulcrum/WorldWard, see scripts/vendor_fulcrum.py) is a verified copy of the
joined WorldWard release without the Historical Grand Archive and reference documents. The
official release checks expect those files, so startup instead checks every vendored file
against VENDOR.json, recorded from the fully verified source checkout.
"""
import hashlib
import json
import os
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parent
ROOT = BASE / 'IRGS_Web'


def verify_vendor():
    vendor = json.loads((BASE / 'VENDOR.json').read_text())
    for relative, expected in vendor['files_sha256'].items():
        path = BASE / relative
        if not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest() != expected:
            raise SystemExit(f'WorldWard engine file missing or changed: {relative}. Re-run scripts/setup_worldward.sh.')
    return vendor


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('IRGS requires Python validation: do not launch with -O.')
    vendor = verify_vendor()
    sys.path.insert(0, str(ROOT))
    os.chdir(ROOT)
    from server import make_server  # noqa: E402  (adds the Engine runtime to sys.path)
    server = make_server(int(os.environ['WORLDWARD_PORT']), folder=os.environ['WORLDWARD_SAVES'])
    print(f"WorldWard {vendor['version']} host ready on 127.0.0.1:{server.server_port} "
          f"(Engine {vendor['component_commits']['engine'][:7]})", flush=True)
    server.serve_forever()
