from pathlib import Path
import json
import yaml
ROOT = Path(__file__).resolve().parents[3]

def test_production_uses_public_boundary_not_legacy_core_api():
    cfg = yaml.safe_load((ROOT/'compose.coolify.yaml').read_text())
    assert cfg['services']['backend']['build']['dockerfile'] == 'deploy/public-api.Dockerfile'
    assert 'database' in cfg['services']
    assert 'identity' in cfg['services']
    assert cfg['services']['database']['networks'] == ['data']
    for service in cfg['services'].values():
        assert 'ports' not in service
        assert 'container_name' not in service

def test_core_version_is_immutable_and_separate():
    lock = json.loads((ROOT/'core.lock.json').read_text())
    assert lock['repository'] == 'https://github.com/arazshah/smart_spatial_system.git'
    assert len(lock['commit']) == 40
    assert all(c in '0123456789abcdef' for c in lock['commit'])
