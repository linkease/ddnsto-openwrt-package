"""Test download-only and offline unpack handoff with an isolated SDK fixture."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


class SDKHandoffTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        scripts = self.root / '.github/scripts'
        scripts.mkdir(parents=True)
        sdk = self.root / '.github/sdk'
        sdk.mkdir()
        for name in ['prepare-apk-sdk.sh', 'apk_sdk.py']:
            shutil.copy2(ROOT / '.github/scripts' / name, scripts / name)
        self.script = scripts / 'prepare-apk-sdk.sh'
        self.payload = b'fixture-sdk-content'
        self.digest = hashlib.sha256(self.payload).hexdigest()
        self.name = 'fixture-sdk.tar.zst'
        (sdk / 'apk-25.12.2.json').write_text(json.dumps({'fixture': {'filename': self.name, 'sha256': self.digest, 'url': 'https://fixture.invalid/'+self.name}}))
        (sdk / 'openwrt-build.asc').write_text('public key fixture')
        self.cache = self.root / 'cache'
        self.cache.mkdir()
        self.log = self.root / 'calls'
        tools = self.root / 'tools'
        tools.mkdir()
        tool = '''#!/usr/bin/env python3
import os,pathlib,sys
name=pathlib.Path(sys.argv[0]).name;args=sys.argv[1:]
with open(os.environ['CALL_LOG'],'a') as log:log.write(name+'\\n')
if name=='aria2c':
 if os.environ.get('FAIL_NETWORK'):sys.exit(1)
 directory=next(a.split('=',1)[1] for a in args if a.startswith('--dir='))
 output=next(a.split('=',1)[1] for a in args if a.startswith('--out='))
 pathlib.Path(directory,output).write_bytes(b'corrupt' if os.environ.get('CORRUPT_DOWNLOAD') else b'fixture-sdk-content')
elif name=='curl':
 if os.environ.get('FAIL_NETWORK'):sys.exit(1)
 output=pathlib.Path(args[args.index('--output')+1]);url=args[-1]
 output.write_text('signature' if url.endswith('.asc') else os.environ['SDK_SHA256']+' *'+os.environ['SDK_FILENAME']+'\\n')
elif name=='gpg' and '--verify' in args and os.environ.get('BAD_SIGNATURE'):sys.exit(1)
'''
        for name in ['aria2c', 'curl', 'gpg', 'tar']:
            p=tools/name;p.write_text(tool);p.chmod(0o755)
        self.env=dict(os.environ, SDK_FILENAME=self.name, SDK_SHA256=self.digest,
                      SDK_URL='https://fixture.invalid/'+self.name, SDK_ARCH='fixture',
                      SDK_DIR=str(self.root/'sdk'), SDK_CACHE=str(self.cache),
                      CALL_LOG=str(self.log),PATH=str(tools)+':'+os.environ['PATH'])

    def run_phase(self, phase, **env):
        return subprocess.run(['bash',str(self.script),phase],env=dict(self.env,**env),
                              capture_output=True,text=True,timeout=10)

    def test_download_only_does_not_unpack(self):
        r=self.run_phase('download');self.assertEqual(r.returncode,0,r.stderr)
        self.assertNotIn('tar',self.log.read_text().splitlines())
        self.assertIn('aria2c',self.log.read_text())

    def test_unpack_reuses_signed_cache_without_network(self):
        r=self.run_phase('download');self.assertEqual(r.returncode,0,r.stderr)
        self.log.write_text('')
        r=self.run_phase('unpack',FAIL_NETWORK='1');self.assertEqual(r.returncode,0,r.stderr)
        self.assertNotIn('curl',self.log.read_text());self.assertNotIn('aria2c',self.log.read_text())
        self.assertIn('tar',self.log.read_text())

    def test_unpack_missing_cache_fails_without_downloading(self):
        r=self.run_phase('unpack');self.assertNotEqual(r.returncode,0)
        self.assertFalse(self.log.exists(),r.stderr)

    def test_corrupt_download_is_not_promoted(self):
        r=self.run_phase('download',CORRUPT_DOWNLOAD='1');self.assertNotEqual(r.returncode,0)
        self.assertFalse((self.cache/self.name).exists())

    def test_invalid_manifest_never_unpacks(self):
        r=self.run_phase('download',BAD_SIGNATURE='1');self.assertNotEqual(r.returncode,0)
        self.assertNotIn('tar',self.log.read_text())
