"""Pinned release SDK selection and cache integrity, independent of network."""
import importlib.util
import pathlib
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]


class ApkSDKTests(unittest.TestCase):
    def setUp(self):
        spec = importlib.util.spec_from_file_location('apk_sdk', ROOT / '.github/scripts/apk_sdk.py')
        self.sdk = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.sdk)

    def test_every_existing_arch_has_a_release_sdk(self):
        for arch in ['x86_64', 'aarch64_generic', 'arm_cortex-a9', 'mipsel_24kc']:
            item = self.sdk.select(arch)
            self.assertIn('/releases/25.12.2/', item['url'])
            self.assertNotIn('snapshots', item['url'])
            self.assertEqual(len(item['sha256']), 64)

    def test_cortex_a9_is_not_silently_replaced_with_a7(self):
        self.assertIn('bcm53xx-generic', self.sdk.select('arm_cortex-a9')['filename'])
        with self.assertRaises(ValueError):
            self.sdk.select('arm_cortex-a7')

    def test_corrupt_cached_archive_is_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            archive = pathlib.Path(td) / 'sdk.tar.zst'
            archive.write_bytes(b'corrupt cache entry')
            with self.assertRaises(ValueError):
                self.sdk.verify(archive, '0' * 64)

    def test_valid_archive_is_accepted(self):
        import hashlib
        with tempfile.TemporaryDirectory() as td:
            archive = pathlib.Path(td) / 'sdk.tar.zst'
            archive.write_bytes(b'fixture SDK')
            self.sdk.verify(archive, hashlib.sha256(archive.read_bytes()).hexdigest())


if __name__ == '__main__':
    unittest.main()
