"""Every verified source file must be committed, not hidden by an ignore rule."""
import json
from pathlib import Path
import subprocess
import unittest

ROOT = Path(__file__).resolve().parents[2]


@unittest.skipUnless((ROOT / '.git').exists(), 'needs a Git checkout')
class ManifestTrackedTests(unittest.TestCase):
    def test_no_manifest_file_is_ignored_by_git(self):
        names = [row['path'] for row in json.loads((ROOT / 'DEVELOPMENT_MANIFEST.json').read_text())['files']]
        result = subprocess.run(['git', '-C', str(ROOT), 'check-ignore', '--no-index', '--stdin'],
                                input='\n'.join(names), capture_output=True, text=True)
        self.assertEqual(result.stdout.split(), [], 'Source files hidden by .gitignore')


if __name__ == '__main__':
    unittest.main()
