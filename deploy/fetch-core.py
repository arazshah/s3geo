"""Build the exact reviewed core commit without copying its source into this repository."""
import json
import re
import subprocess
from pathlib import Path
lock=json.loads(Path('/build/core.lock.json').read_text())
if lock['repository']!='https://github.com/arazshah/smart_spatial_system.git' or not re.fullmatch('[a-f0-9]{40}',lock['commit']):
    raise SystemExit('Invalid core lock')
subprocess.run(['git','init','/build/core'],check=True)
subprocess.run(['git','-C','/build/core','remote','add','origin',lock['repository']],check=True)
subprocess.run(['git','-C','/build/core','fetch','--depth','1','origin',lock['commit']],check=True)
subprocess.run(['git','-C','/build/core','checkout','--detach','FETCH_HEAD'],check=True)
subprocess.run(['python','-m','pip','wheel','--no-deps','--wheel-dir','/wheels','/build/core'],check=True)
