"""Verify and extract the immutable upstream UI; no source or bundle edits."""
import argparse
import hashlib
import json
from pathlib import Path
import tarfile
import urllib.request


def verify(archive, lock, destination):
    if hashlib.sha256(Path(archive).read_bytes()).hexdigest()!=lock['sha256']:
        raise ValueError('Frontend archive checksum mismatch')
    with tarfile.open(archive) as tar:
        members=tar.getmembers()
        names=[m.name for m in members]
        if len(set(names))!=len(names) or any(not m.isfile() or Path(m.name).is_absolute() or '..' in Path(m.name).parts or '\\' in m.name for m in members):
            raise ValueError('Unsafe archive member')
        manifest=json.load(tar.extractfile('release-manifest.json'))
        for k in ('version','contract_version','commit'):
            if manifest[k]!=lock[k]:raise ValueError('Frontend manifest mismatch')
        if manifest['pypi_version']!=lock['version'] or manifest['dirty'] is not False:
            raise ValueError('Unreleased frontend')
        if set(names)!=set(manifest['files'])|{'release-manifest.json'}:
            raise ValueError('Frontend inventory mismatch')
        for name,digest in manifest['files'].items():
            if hashlib.sha256(tar.extractfile(name).read()).hexdigest()!=digest:
                raise ValueError('Frontend asset checksum mismatch')
        target=Path(destination)
        target.mkdir(parents=True,exist_ok=False)
        tar.extractall(target,filter='data')
    return manifest


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('destination',type=Path)
    parser.add_argument('--archive',type=Path)
    args=parser.parse_args()
    lock=json.loads(Path(__file__).with_name('frontend.lock.json').read_text())
    expected=f"https://github.com/arazshah/smart_spatial_system/releases/download/v{lock['version']}/smart-spatial-system-{lock['version']}-frontend.tar.gz"
    if lock['url']!=expected:raise ValueError('Unapproved frontend source')
    import tempfile
    with tempfile.TemporaryDirectory() as tmp:
        archive=args.archive or Path(tmp)/'frontend.tar.gz'
        if args.archive is None:urllib.request.urlretrieve(lock['url'],archive)
        verify(archive,lock,args.destination)
