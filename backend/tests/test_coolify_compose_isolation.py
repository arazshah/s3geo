from pathlib import Path
import yaml

ROOT = Path(__file__).resolve().parents[2]

def test_coolify_stack_does_not_claim_shared_host_resources():
    config = yaml.safe_load((ROOT / 'compose.coolify.yaml').read_text())
    assert 'name' not in config
    for service in config['services'].values():
        assert 'ports' not in service
        assert 'container_name' not in service
        assert service.get('network_mode') != 'host'
        assert 'deploy' in service and 'limits' in service['deploy']['resources']
    for category in ('volumes', 'networks'):
        for entry in config.get(category, {}).values():
            assert not (entry or {}).get('external')
            assert 'name' not in (entry or {})
