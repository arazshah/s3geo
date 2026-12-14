import importlib.util
import io
import json
import tarfile
from pathlib import Path
import pytest

spec=importlib.util.spec_from_file_location('fetch_workbench',Path(__file__).resolve().parents[1]/'deploy/fetch-workbench.py')
module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)

def test_tampered_archive_rejected_before_destination_created(tmp_path):
    archive=tmp_path/'bad.tar.gz';archive.write_bytes(b'changed')
    with pytest.raises(ValueError,match='checksum'):
        module.verify(archive,{'sha256':'0'*64},tmp_path/'dist')
    assert not (tmp_path/'dist').exists()

def test_traversal_archive_rejected_even_with_matching_archive_hash(tmp_path):
    import hashlib
    archive=tmp_path/'unsafe.tar.gz'
    with tarfile.open(archive,'w:gz') as tar:
        member=tarfile.TarInfo('../outside');member.size=1;tar.addfile(member,io.BytesIO(b'x'))
    with pytest.raises(ValueError,match='Unsafe'):
        module.verify(archive,{'sha256':hashlib.sha256(archive.read_bytes()).hexdigest()},tmp_path/'dist')
