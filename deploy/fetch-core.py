"""Download the pinned published wheel and verify its release checksum."""
import hashlib
import json
from pathlib import Path
import subprocess

lock=json.loads(Path('/build/core.lock.json').read_text())
if lock['repository']!='https://github.com/arazshah/smart_spatial_system.git' or lock['version']!='0.10.2':
    raise SystemExit('Invalid core lock')
subprocess.run(['python','-m','pip','download','--no-deps','--only-binary=:all:','--dest','/wheels','smart_spatial_system=='+lock['version']],check=True)
wheels=list(Path('/wheels').glob('*.whl'))
if len(wheels)!=1 or hashlib.sha256(wheels[0].read_bytes()).hexdigest()!=lock['wheel_sha256']:
    raise SystemExit('Published wheel checksum mismatch')
