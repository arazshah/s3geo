"""Read a pinned core checkout without importing or modifying its code."""
import argparse
import json
from pathlib import Path
import re
import subprocess
import tomllib


def inspect_checkout(root: Path, expected_commit: str) -> dict:
    root = Path(root).resolve()
    if not root.is_dir():
        raise ValueError('Core checkout does not exist')
    if not re.fullmatch(r'[0-9a-f]{40}', expected_commit):
        raise ValueError('Expected revision must be a full commit hash')
    try:
        commit = subprocess.check_output(
            ['git', '-C', str(root), 'rev-parse', 'HEAD'], text=True, stderr=subprocess.PIPE,
        ).strip()
    except subprocess.CalledProcessError as exc:
        raise ValueError('Invalid core checkout') from exc
    if commit != expected_commit:
        raise ValueError('Core revision differs from locked revision')
    project = tomllib.loads((root / 'pyproject.toml').read_text())['project']
    if project['name'].replace('-', '_') != 'smart_spatial_system':
        raise ValueError('Unexpected core distribution')
    return {
        'commit': commit,
        'version': project['version'],
        'frontend_present': (root / 'frontend/package.json').is_file(),
        'runtime_availability': 'not_verified',
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('checkout', type=Path)
    parser.add_argument('--lock', type=Path, default=Path(__file__).resolve().parents[1] / 'core.lock.json')
    args = parser.parse_args()
    lock = json.loads(args.lock.read_text())
    print(json.dumps(inspect_checkout(args.checkout, lock['commit']), indent=2))


if __name__ == '__main__':
    main()
