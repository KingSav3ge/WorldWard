import base64
import hashlib
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import package_windows  # noqa: E402


class PackageWindowsTests(unittest.TestCase):
    def test_rejects_a_python_package_with_the_wrong_hash(self):
        with tempfile.TemporaryDirectory() as folder:
            fake = Path(folder) / 'python.nupkg'
            fake.write_bytes(b'not the pinned package')
            with self.assertRaises(SystemExit):
                package_windows.python_package(fake)

    def test_pin_is_a_sha512(self):
        self.assertEqual(len(base64.b64decode(package_windows.PYTHON_SHA512)), hashlib.sha512().digest_size)


if __name__ == '__main__':
    unittest.main()
