"""Exercise SDK initialization with deterministic download/signature fixtures."""
import hashlib
import io
import os
from pathlib import Path
import subprocess
import tarfile
import tempfile
import time
import unittest

SCRIPT = Path(__file__).resolve().parents[1] / '.github/scripts/setup-sdk.sh'
ARCHIVE = 'openwrt-sdk-test-x86-64_gcc-14_musl.Linux-x86_64.tar.xz'


class SDKSetupTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.source = self.root / 'source'
        self.source.mkdir()
        self.work = self.root / 'work'
        self.work.mkdir()
        tools = self.root / 'tools'
        tools.mkdir()
        keys = self.root / 'keys'
        keys.mkdir()
        (keys / 'test.asc').write_text('fixture public key')
        with tarfile.open(self.source / ARCHIVE, 'w:xz') as archive:
            item = tarfile.TarInfo('sdk/ready')
            item.size = 2
            archive.addfile(item, io.BytesIO(b'ok'))
        digest = hashlib.sha256((self.source / ARCHIVE).read_bytes()).hexdigest()
        (self.source / 'sha256sums').write_text(digest + ' *' + ARCHIVE + '\n')
        (self.source / 'sha256sums.asc').write_text('signature fixture')
        self.log = self.root / 'downloads'
        self.env = dict(os.environ, PATH=str(tools) + ':' + os.environ['PATH'],
                        FIXTURE_SOURCE=str(self.source), FIXTURE_LOG=str(self.log),
                        SDK_KEYS_DIR=str(keys), FILE_HOST='https://fixture.invalid',
                        SDK_DOWNLOAD_HOSTS='https://fixture.invalid',
                        DOWNLOAD_FILE=r'sdk-.*Linux-x86_64.tar.[xz|zst]',
                        SDK_DOWNLOAD_ATTEMPTS='2', SDK_RETRY_DELAY='0',
                        SDK_DOWNLOAD_TIMEOUT='1')
        wget = tools / 'wget'
        wget.write_text('''#!/usr/bin/env python3
import os, pathlib, shutil, sys, time
args=sys.argv[1:]; name=args[-1].rsplit('/',1)[-1]
log=pathlib.Path(os.environ['FIXTURE_LOG'])
with log.open('a') as f: f.write(name+'\\n')
with pathlib.Path(str(log)+'.urls').open('a') as f: f.write(args[-1]+'\\n')
if os.environ.get('FAIL_PRIMARY') and args[-1].startswith('https://fixture.invalid/'):
 sys.exit(8)
if os.environ.get('REQUIRE_RESUME') and name.endswith('.tar.xz'):
 dest=pathlib.Path(args[args.index('-O')+1]); content=(pathlib.Path(os.environ['FIXTURE_SOURCE'])/name).read_bytes()
 if log.read_text().splitlines().count(name)==1:
  dest.write_bytes(content[:len(content)//2]);sys.exit(8)
 if '--continue' not in args or not dest.exists() or not content.startswith(dest.read_bytes()):sys.exit(8)
 dest.write_bytes(content);sys.exit(0)
if name.endswith('.tar.xz'):
 if os.environ.get('HANG'): time.sleep(10)
 if os.environ.get('FAIL_DOWNLOAD'): sys.exit(8)
 if os.environ.get('FAIL_ONCE') and log.read_text().splitlines().count(name)==1:
  pathlib.Path(args[args.index('-O')+1]).write_text('partial');sys.exit(8)
shutil.copyfile(pathlib.Path(os.environ['FIXTURE_SOURCE'])/name,args[args.index('-O')+1])
''')
        gpg = tools / 'gpg'
        gpg.write_text('''#!/bin/sh
if [ "$1" = "--with-fingerprint" ] && [ "${BAD_SIGNATURE:-}" = 1 ]; then exit 1; fi
exit 0
''')
        wget.chmod(0o755)
        gpg.chmod(0o755)

    def run_setup(self, **env):
        return subprocess.run(['bash', str(SCRIPT)], cwd=self.work,
                              env=dict(self.env, **env), text=True,
                              stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=8)

    def test_success_downloads_and_extracts_verified_sdk(self):
        result = self.run_setup()
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertEqual((self.work / 'ready').read_text(), 'ok')
        self.assertIn(ARCHIVE, result.stdout)

    def test_failed_download_retries_without_using_partial_file(self):
        result = self.run_setup(FAIL_ONCE='1')
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertEqual(self.log.read_text().splitlines().count(ARCHIVE), 2)

    def test_stalled_download_has_bounded_retries(self):
        start = time.monotonic()
        result = self.run_setup(HANG='1')
        self.assertNotEqual(result.returncode, 0)
        self.assertLess(time.monotonic() - start, 6)
        self.assertTrue(self.log.exists(), result.stdout)
        self.assertEqual(self.log.read_text().splitlines().count(ARCHIVE), 2)
        self.assertIn('Download failed', result.stdout)
        self.assertFalse((self.work / 'ready').exists())

    def test_bad_signature_stops_before_archive_download(self):
        result = self.run_setup(BAD_SIGNATURE='1')
        self.assertNotEqual(result.returncode, 0)
        self.assertTrue(self.log.exists(), result.stdout)
        self.assertNotIn(ARCHIVE, self.log.read_text())

    def test_ambiguous_sdk_selection_is_rejected(self):
        p = self.source / 'sha256sums'
        p.write_text(p.read_text() + p.read_text().replace('-test-', '-other-'))
        result = self.run_setup()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('exactly one SDK', result.stdout)
        self.assertNotIn(ARCHIVE, self.log.read_text())

    def test_interrupted_download_resumes_verified_bytes(self):
        result = self.run_setup(REQUIRE_RESUME='1')
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertEqual(self.log.read_text().splitlines().count(ARCHIVE), 2)
        self.assertEqual((self.work / 'ready').read_text(), 'ok')

    def test_unavailable_source_switches_whole_signed_manifest_pair(self):
        result = self.run_setup(FAIL_PRIMARY='1', SDK_DOWNLOAD_HOSTS=
                                'https://fixture.invalid https://backup.invalid')
        self.assertEqual(result.returncode, 0, result.stdout)
        urls = Path(str(self.log) + '.urls').read_text().splitlines()
        self.assertTrue(any('backup.invalid' in u and u.endswith('/sha256sums') for u in urls))
        self.assertTrue(any('backup.invalid' in u and u.endswith('/sha256sums.asc') for u in urls))
        self.assertFalse(any('fixture.invalid' in u and u.endswith('/sha256sums.asc') for u in urls))

    def test_missing_sdk_is_rejected_before_download(self):
        (self.source / 'sha256sums').write_text('0' * 64 + ' *other-image.tar.xz\n')
        result = self.run_setup()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('exactly one SDK', result.stdout)
        self.assertNotIn(ARCHIVE, self.log.read_text())

    def test_download_errors_exhaust_retries(self):
        result = self.run_setup(FAIL_DOWNLOAD='1')
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(self.log.read_text().splitlines().count(ARCHIVE), 2)
        self.assertIn('Download failed', result.stdout)
        self.assertFalse((self.work / 'ready').exists())

    def test_wrong_checksum_does_not_extract(self):
        (self.source / ARCHIVE).write_bytes(b'corrupt download')
        result = self.run_setup()
        self.assertNotEqual(result.returncode, 0)
        self.assertTrue(self.log.exists(), result.stdout)
        self.assertIn(ARCHIVE, self.log.read_text())
        self.assertFalse((self.work / 'ready').exists())


if __name__ == '__main__':
    unittest.main()
