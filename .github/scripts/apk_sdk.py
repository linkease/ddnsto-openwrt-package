#!/usr/bin/env python3
"""Select immutable APK SDK coordinates and verify cached archive bytes."""
import argparse
import hashlib
import json
from pathlib import Path

LOCK = Path(__file__).resolve().parents[1] / 'sdk/apk-25.12.2.json'


def select(arch):
    entries = json.loads(LOCK.read_text())
    if arch not in entries:
        raise ValueError('Unsupported APK architecture: ' + arch)
    return entries[arch]


def verify(path, expected):
    digest = hashlib.sha256()
    with Path(path).open('rb') as file:
        for block in iter(lambda: file.read(1024 * 1024), b''):
            digest.update(block)
    if digest.hexdigest() != expected:
        raise ValueError('SDK SHA256 mismatch: ' + str(path))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('arch')
    parser.add_argument('--verify', type=Path)
    args = parser.parse_args()
    item = select(args.arch)
    if args.verify:
        verify(args.verify, item['sha256'])
        return
    for key, value in [('SDK_FILENAME', item['filename']), ('SDK_URL', item['url']),
                       ('SDK_SHA256', item['sha256']), ('SDK_RELEASE', '25.12.2')]:
        print(key + '=' + value)


if __name__ == '__main__':
    main()
