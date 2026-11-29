"""Build a Windows package of WorldWard with Python included.

Contains exactly the verified portable development inventory (as
package_development.py) plus the official CPython for Windows, unpacked into
IRGS_Development/runtime/python. Start-IRGS.cmd uses that Python first, so no
separate install is needed. The Python package is the NuGet "python" release
published by the Python Software Foundation, pinned by version and SHA-512.
Never includes user data, saves or settings.
"""
from __future__ import annotations

import argparse
import base64
import hashlib
import io
import json
from pathlib import Path
import urllib.request
import zipfile

from verify_development import ROOT, MANIFEST, safe_path, verify

PYTHON_VERSION = '3.13.17'
PYTHON_SHA512 = 'DmZ5KLtPGVc8bNiPZRM7LgeyQ6XHFvM1tWqma7nsb4IyglbSLDop4joCdqxcam14YhH+q1JIkK0eVmKRlsaynA=='
PYTHON_URL = f'https://api.nuget.org/v3-flatcontainer/python/{PYTHON_VERSION}/python.{PYTHON_VERSION}.nupkg'
PREFIX = 'IRGS_Development/'


def python_package(path: Path | None) -> bytes:
    data = path.read_bytes() if path else urllib.request.urlopen(PYTHON_URL, timeout=120).read()
    if base64.b64encode(hashlib.sha512(data).digest()).decode() != PYTHON_SHA512:
        raise SystemExit('The Python package does not match its pinned SHA-512')
    return data


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path)
    parser.add_argument('--python-nupkg', type=Path, help='local copy of the pinned NuGet package')
    args = parser.parse_args()
    version = json.loads((ROOT / 'VERSION.json').read_text())['version']
    output = (args.output or ROOT.parent / f'WorldWard-{version}-Windows.zip').resolve()
    if output.is_relative_to(ROOT):
        raise SystemExit('Write the package outside the source checkout')
    verification = verify()
    manifest = json.loads((ROOT / MANIFEST).read_text(encoding='utf-8'))
    nupkg = zipfile.ZipFile(io.BytesIO(python_package(args.python_nupkg)))
    runtime = [i for i in nupkg.infolist() if i.filename.startswith('tools/') and not i.is_dir()]
    if not any(i.filename == 'tools/python.exe' for i in runtime):
        raise SystemExit('Unexpected Python package layout')
    temporary = output.with_name(output.name + '.tmp')
    with zipfile.ZipFile(temporary, 'w', compression=zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
        for entry in manifest['files']:
            path = safe_path(ROOT, entry['path'])
            data = path.read_bytes()
            if len(data) != entry['bytes'] or hashlib.sha256(data).hexdigest() != entry['sha256']:
                raise SystemExit('Source changed after verification: ' + entry['path'])
            archive.writestr(PREFIX + entry['path'], data)
        archive.writestr(PREFIX + MANIFEST, (ROOT / MANIFEST).read_bytes())
        for info in runtime:
            archive.writestr(PREFIX + 'runtime/python/' + info.filename[len('tools/'):], nupkg.read(info))
        archive.writestr(PREFIX + 'runtime/PYTHON_SOURCE.json', json.dumps({
            'distribution': 'CPython for Windows (NuGet package "python")', 'publisher': 'Python Software Foundation',
            'version': PYTHON_VERSION, 'url': PYTHON_URL, 'sha512_base64': PYTHON_SHA512,
            'license': 'runtime/python/LICENSE.txt'}, indent=1) + '\n')
    temporary.replace(output)
    checksum = hashlib.sha256(output.read_bytes()).hexdigest()
    output.with_name(output.name + '.sha256').write_text(checksum + '  ' + output.name + '\n', encoding='utf-8')
    print(json.dumps({'status': 'packaged', 'archive': str(output), 'sha256': checksum,
                      'development_files': len(manifest['files']) + 1, 'python_files': len(runtime),
                      'python': PYTHON_VERSION, 'development_verified': verification.get('status', 'verified')}))


if __name__ == '__main__':
    main()
