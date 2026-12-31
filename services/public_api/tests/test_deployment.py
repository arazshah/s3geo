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
    frontend = json.loads((ROOT/'deploy/frontend.lock.json').read_text())
    assert lock['version'] == frontend['version'] == '0.10.2'
    assert lock['commit'] == frontend['commit']
    assert lock['repository'] == 'https://github.com/arazshah/smart_spatial_system.git'
    assert len(lock['commit']) == 40
    assert all(c in '0123456789abcdef' for c in lock['commit'])

def test_live_identity_and_storage_configuration_reach_execution_services():
    realm=json.loads((ROOT/'deploy/keycloak/s3geo-realm.json').read_text())
    web=next(c for c in realm['clients'] if c['clientId']=='s3geo-web')
    assert 'https://live.s3geo.com/api/v1/auth/callback' in web['redirectUris']
    assert any(p['protocolMapper']=='oidc-amr-mapper' for p in web['protocolMappers'])
    for filename in ('compose.coolify.yaml','compose.release.yaml'):
        cfg=yaml.safe_load((ROOT/filename).read_text())
        assert 'application' in cfg['services']['maintenance']['networks']
        for name in ('backend','worker','maintenance'):
            env=cfg['services'][name]['environment']
            assert 'S3GEO_S3_ENDPOINT_URL' in env
            assert 'S3GEO_STORAGE_PROFILE' in env
            assert 'S3GEO_LLM_API_KEY' in env


def test_release_packages_and_selects_original_workbench():
    dockerfile=(ROOT/'deploy/public-api.Dockerfile').read_text()
    assert 'fetch-workbench.py /opt/s3geo/workbench' in dockerfile
    assert 'COPY --from=workbench /opt/s3geo/workbench /opt/s3geo/workbench' in dockerfile
    for filename in ('compose.coolify.yaml','compose.release.yaml'):
        cfg=yaml.safe_load((ROOT/filename).read_text())
        assert cfg['services']['backend']['environment']['S3GEO_WORKBENCH_ARTIFACT_DIR'] == '${S3GEO_WORKBENCH_ARTIFACT_DIR:-}'
    nginx=(ROOT/'deploy/nginx.conf').read_text()
    assert 'live.s3geo.com /live;' in nginx
    assert 'location = /live' in nginx and 'location /workbench/' in nginx
    assert 'location /host/' in nginx
    assert 'https://*.tile.openstreetmap.org' in nginx
    assert 'https://*.basemaps.cartocdn.com' in nginx
