# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Robert Kingston

import hashlib
import os
import shutil
import subprocess
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parent


class InstallerTests(unittest.TestCase):
    def install_release(self, home, content, *, digest=None):
        assets = home / 'latest/download'
        assets.mkdir(parents=True)
        (assets / 'kettyl').write_bytes(content)
        digest = digest or hashlib.sha256(content).hexdigest()
        (assets / 'SHA256SUMS').write_text(f'{digest}  kettyl\n')
        env = dict(os.environ, HOME=str(home), KETTYL_RELEASE_URL=home.as_uri(), KETTYL_VERSION='latest')
        return subprocess.run(['sh'], input=(ROOT / 'install.sh').read_text(), cwd=home, env=env,
                              capture_output=True, text=True, timeout=5, check=False)

    def test_install_and_upgrade(self):
        with TemporaryDirectory() as tmp:
            home = Path(tmp)
            installed = home / '.local/bin/kettyl'
            expected = subprocess.check_output([sys.executable, ROOT / 'kettyl', '--version'])
            first = self.install_release(home, (ROOT / 'kettyl').read_bytes())
            self.assertEqual(first.returncode, 0, first.stderr)
            self.assertEqual(subprocess.check_output([installed, '--version']), expected)

            installed.write_bytes(b'previous version')
            subprocess.run(['sh', ROOT / 'install.sh'], env=dict(os.environ, HOME=tmp),
                           check=True, capture_output=True, timeout=5)
            self.assertEqual(subprocess.check_output([installed, '--version']), expected)

    def test_verified_but_broken_release_preserves_existing_install(self):
        with TemporaryDirectory() as tmp:
            home = Path(tmp)
            installed = home / '.local/bin/kettyl'
            installed.parent.mkdir(parents=True)
            installed.write_bytes(b'previous version')
            result = self.install_release(home, b'#!/bin/sh\nexit 1\n')
            self.assertNotEqual(result.returncode, 0)
            self.assertIn('startup check', result.stderr)
            self.assertEqual(installed.read_bytes(), b'previous version')

    def test_missing_or_unsupported_python_preserves_checkout_install(self):
        with TemporaryDirectory() as tmp:
            home = Path(tmp)
            installed = home / '.local/bin/kettyl'
            installed.parent.mkdir(parents=True)
            installed.write_bytes(b'previous version')
            for python in ('missing', 'old'):
                with self.subTest(python=python):
                    if python == 'old':
                        interpreter = home / 'python3'
                        interpreter.write_text('#!/bin/sh\nexit 1\n')
                        interpreter.chmod(0o755)
                    result = subprocess.run(['/bin/sh', ROOT / 'install.sh'], env=dict(os.environ, HOME=tmp, PATH=tmp),
                                            capture_output=True, text=True, timeout=5, check=False)
                    self.assertNotEqual(result.returncode, 0)
                    self.assertIn('Python 3.8', result.stderr)
                    self.assertEqual(installed.read_bytes(), b'previous version')

    def test_bad_checksum_preserves_existing_install(self):
        with TemporaryDirectory() as tmp:
            home = Path(tmp)
            installed = home / '.local/bin/kettyl'
            installed.parent.mkdir(parents=True)
            installed.write_bytes(b'previous version')
            result = self.install_release(home, b'corrupt download', digest='0' * 64)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn('SHA-256 checksum mismatch', result.stderr)
            self.assertEqual(installed.read_bytes(), b'previous version')


class ReleaseTests(unittest.TestCase):
    def test_prepare_extracts_only_tagged_notes_and_refreshes_assets(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            script = root / 'scripts/release.py'
            script.parent.mkdir()
            for asset in ('scripts/release.py', 'kettyl', 'install.sh'):
                shutil.copy2(ROOT / asset, root / asset)
            version = subprocess.check_output([sys.executable, root / 'kettyl', '--version'], text=True).split()[1]
            (root / 'CHANGELOG.md').write_text(
                f'## [Unreleased]\n\nNewer changes\n\n## [{version}] - 2026-12-15\n\n'
                '### Added\n\n- Timers\n\n## [older]\n\nOlder changes\n\n[older]: https://example.org\n')
            for attempt in range(2):
                if attempt:
                    (root / 'install.sh').write_text('# Updated installer\n')
                notes = subprocess.check_output([sys.executable, script, 'prepare', f'v{version}'], cwd=root, text=True)
                self.assertEqual(notes, '### Added\n\n- Timers\n')
                sums = (root / 'dist/SHA256SUMS').read_text().splitlines()
                for asset in ('kettyl', 'install.sh'):
                    data = (root / asset).read_bytes()
                    self.assertEqual((root / 'dist' / asset).read_bytes(), data)
                    self.assertIn(f'{hashlib.sha256(data).hexdigest()}  {asset}', sums)

    def test_mismatched_tag_does_not_stage_release(self):
        with TemporaryDirectory() as tmp:
            result = subprocess.run([sys.executable, ROOT / 'scripts/release.py', 'prepare', 'vwrong'],
                                    cwd=tmp, capture_output=True, text=True, check=False)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn('does not match kettyl version', result.stderr)
            self.assertFalse((Path(tmp) / 'dist').exists())
