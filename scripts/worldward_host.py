"""Run the official WorldWard IRGS_Web host (Fulcrum Engine) on loopback with a persistent save folder."""
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent / 'IRGS_Web'
sys.path.insert(0, str(ROOT))
os.chdir(ROOT)

from server import make_server  # noqa: E402  (adds the Engine runtime to sys.path)
from release_integrity import verify_release  # noqa: E402
from app_integrity import verify_app  # noqa: E402
from catalog_paths import verify_catalog  # noqa: E402

if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('IRGS requires Python validation: do not launch with -O.')
    verify_release()
    verify_app()
    verify_catalog()
    server = make_server(int(os.environ['WORLDWARD_PORT']), folder=os.environ['WORLDWARD_SAVES'])
    print(f'WorldWard host ready on 127.0.0.1:{server.server_port}', flush=True)
    server.serve_forever()
