import importlib.util
import subprocess
from pathlib import Path

import pytest

spec = importlib.util.spec_from_file_location('core_contract', Path(__file__).parents[1] / 'deploy/core_contract.py')
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


def checkout(tmp_path):
    subprocess.run(['git', 'init', '-q', str(tmp_path)], check=True)
    (tmp_path / 'pyproject.toml').write_text('[project]\nname="smart_spatial_system"\nversion="0.7.0"\n')
    (tmp_path / 'frontend').mkdir()
    (tmp_path / 'frontend/package.json').write_text('{}')
    subprocess.run(['git', '-C', str(tmp_path), 'add', '.'], check=True)
    subprocess.run(['git', '-C', str(tmp_path), '-c', 'user.name=Test', '-c', 'user.email=test@example.com', 'commit', '-qm', 'fixture'], check=True)
    return subprocess.check_output(['git', '-C', str(tmp_path), 'rev-parse', 'HEAD'], text=True).strip()


def test_snapshot_verifies_revision_without_executing_package(tmp_path):
    commit = checkout(tmp_path)
    result = module.inspect_checkout(tmp_path, commit)
    assert result['commit'] == commit
    assert result['version'] == '0.7.0'
    assert result['frontend_present'] is True
    assert result['runtime_availability'] == 'not_verified'


def test_wrong_revision_rejected(tmp_path):
    checkout(tmp_path)
    with pytest.raises(ValueError, match='revision'):
        module.inspect_checkout(tmp_path, '0' * 40)


def test_missing_checkout_rejected(tmp_path):
    with pytest.raises(ValueError, match='checkout'):
        module.inspect_checkout(tmp_path / 'missing', '0' * 40)
