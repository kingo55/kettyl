# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Robert Kingston

import argparse
import hashlib
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def version_for(tag):
    _, version = subprocess.check_output([sys.executable, ROOT / 'kettyl', '--version'], text=True).split()
    if tag != f'v{version}':
        sys.exit(f'Tag {tag!r} does not match kettyl version v{version}.')
    return version


def prepare(version):
    changelog = (ROOT / 'CHANGELOG.md').read_text(encoding='utf-8')
    section = re.search(rf'^## \[{re.escape(version)}\](?: - [^\n]+)?\n(.*?)(?=^## |^\[[^\]\n]+\]:|\Z)',
                        changelog, re.MULTILINE | re.DOTALL)
    if not section or not section[1].strip():
        sys.exit(f'No release notes for {version} in CHANGELOG.md.')
    dist = Path('dist')
    dist.mkdir(exist_ok=True)
    with (dist / 'SHA256SUMS').open('w', encoding='ascii') as sums:
        for asset in ('kettyl', 'install.sh'):
            path = dist / asset
            shutil.copy2(ROOT / asset, path)
            digest = hashlib.sha256()
            with path.open('rb') as f:
                for chunk in iter(lambda: f.read(65536), b''):
                    digest.update(chunk)
            print(f'{digest.hexdigest()}  {asset}', file=sums)
    print(section[1].strip())


def main():
    cli = argparse.ArgumentParser(description='Prepare kettyl release assets or render the Homebrew formula.')
    commands = cli.add_subparsers(dest='command', required=True)
    commands.add_parser('prepare').add_argument('tag')
    formula = commands.add_parser('formula')
    formula.add_argument('tag')
    formula.add_argument('sha256')
    args = cli.parse_args()
    version = version_for(args.tag)
    if args.command == 'prepare':
        prepare(version)
    else:
        if not re.fullmatch('[0-9a-f]{64}', args.sha256):
            cli.error('expected a lowercase SHA-256 digest')
        template = (ROOT / 'packaging/homebrew/kettyl.rb').read_text(encoding='utf-8')
        print(template.replace('@VERSION@', version).replace('@SHA256@', args.sha256), end='')


if __name__ == '__main__':
    main()
