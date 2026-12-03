#!/usr/bin/env python3
"""Conservative preflight for PelicanHub's observed PHP operation checks."""

import argparse
import os
import re
import subprocess
import sys
from pathlib import Path


# Match raw text, not PHP tokens: the Hub also reported EXEC inside SQL.
BANNED = re.compile(rb"\b(chmod|exec|fwrite|link|rename|unlink)\s*\(", re.IGNORECASE)


def findings(root: Path):
    paths = subprocess.check_output(
        ['git', 'ls-files', '-z', '--cached', '--others', '--exclude-standard'],
        cwd=root,
    )
    for raw in sorted(set(paths.split(b'\0'))):
        if not raw.lower().endswith(b'.php'):
            continue
        relative = os.fsdecode(raw)
        path = root / relative
        if path.is_symlink():
            yield f'{relative}: PHP symlinks cannot be checked safely'
            continue
        data = path.read_bytes()
        for call in BANNED.finditer(data):
            number = data.count(b'\n', 0, call.start()) + 1
            yield f'{relative}:{number}: {call[1].decode().lower()}()'


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=Path(__file__).resolve().parents[1])
    args = parser.parse_args()
    try:
        violations = list(findings(args.root))
    except (OSError, subprocess.CalledProcessError) as error:
        print(f'PelicanHub preflight could not complete: {error}', file=sys.stderr)
        return 2
    if violations:
        print('PelicanHub preflight blocked: banned file or process operations detected:', file=sys.stderr)
        for violation in violations:
            print(f'  {violation}', file=sys.stderr)
        return 1
    print('PelicanHub preflight: no known banned operations found (Hub approval is separate).')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
