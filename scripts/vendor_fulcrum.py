"""Vendor the official WorldWard Fulcrum Engine host into this app.

Copies the playable runtime from a verified WorldWard joined checkout into
fulcrum/WorldWard/: the Fulcrum Engine runtime and data (IRGS_3_3), the
official App host (IRGS_Web) and the Catalog data (IRGS_Catalog). Left out:
the 512 MB Historical Grand Archive, reference documents and images, tests,
evidence and saves. VENDOR.json records the exact source commits and a
SHA-256 for every vendored file; the host checks them at startup.

Usage:
    python3 scripts/vendor_fulcrum.py /path/to/WorldWard   # a clean, verified checkout of main
"""
import hashlib
import json
import shutil
import subprocess
import sys
from pathlib import Path, PurePosixPath

APP = Path(__file__).resolve().parent.parent
DEST = APP / 'fulcrum' / 'WorldWard'
ROOTS = ('IRGS_3_3', 'IRGS_Web', 'IRGS_Catalog')
TOP_FILES = ('VERSION.json', 'COMPONENTS.json')
SKIP_DIRS = {'tests', '__pycache__', 'results', 'historical_details', 'saves', 'trash', 'live', 'cache',
             'source_documents', 'provenance', 'qualification', 'evidence'}
SKIP_SUFFIXES = {'.pdf', '.docx', '.zip', '.png', '.jpg', '.jpeg', '.gif', '.webp', '.pyc', '.log',
                 '.tmp', '.bak', '.ps1', '.cmd', '.sha256', '.patch'}
# The official host serves its own interface; keep it complete for debugging on 127.0.0.1.
KEEP_ANY = ('IRGS_Web/static/',)


def wanted(relative):
    path = PurePosixPath(relative)
    if relative.startswith(KEEP_ANY):
        return True
    if set(path.parts[:-1]) & SKIP_DIRS:
        return False
    if path.name.startswith('test_') and path.suffix == '.py':
        return False
    if path.suffix.lower() == '.md' and not relative.startswith('IRGS_3_3/catalog/campaigns/'):
        return False
    return path.suffix.lower() not in SKIP_SUFFIXES and '.part' not in path.suffix


def git(source, *args):
    return subprocess.check_output(['git', '-C', str(source), *args], text=True).strip()


def main():
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    source = Path(sys.argv[1]).resolve()
    if git(source, 'status', '--porcelain'):
        raise SystemExit('Use a clean WorldWard checkout')
    # The checkout's own full verification must pass before anything is copied.
    subprocess.run([sys.executable, '-B', str(source / 'tools' / 'verify_development.py')],
                   check=True, stdout=subprocess.DEVNULL)
    components = json.loads((source / 'COMPONENTS.json').read_text())
    files = {}
    for name in TOP_FILES:
        files[name] = source / name
    for root in ROOTS:
        for path in sorted((source / root).rglob('*')):
            relative = path.relative_to(source).as_posix()
            if path.is_file() and not path.is_symlink() and wanted(relative):
                files[relative] = path
    if DEST.exists():
        shutil.rmtree(DEST)
    manifest = {}
    for relative, path in sorted(files.items()):
        target = DEST / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        data = path.read_bytes()
        target.write_bytes(data)
        manifest[relative] = hashlib.sha256(data).hexdigest()
    vendor = {
        'schema_version': 1,
        'product': 'WorldWard', 'engine': 'Fulcrum Engine',
        'version': json.loads((source / 'VERSION.json').read_text())['version'],
        'source_repository': 'KingSav3ge/WorldWard',
        'source_commit': git(source, 'rev-parse', 'HEAD'),
        'component_commits': {k: components[k]['commit'] for k in ('engine', 'app', 'catalog')},
        'omitted': 'Historical Grand Archive, reference documents and images, tests, evidence, saves',
        'files_sha256': manifest,
    }
    (DEST / 'VENDOR.json').write_text(json.dumps(vendor, indent=1, sort_keys=True) + '\n')
    shutil.copy(APP / 'scripts' / 'worldward_host.py', DEST / 'emergent_host.py')
    print(json.dumps({k: vendor[k] for k in ('version', 'source_commit', 'component_commits')}
                     | {'files': len(manifest)}, indent=1))


if __name__ == '__main__':
    main()
