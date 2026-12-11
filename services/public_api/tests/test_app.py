import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError
from s3geo_public.settings import Settings
from s3geo_public.app import create_app

ENV = dict(issuer='https://auth.s3geo.com/realms/s3geo', audience='https://mcp.s3geo.com/mcp')

def test_configuration_fails_closed():
    with pytest.raises(ValidationError):
        Settings(_env_file=None)
    with pytest.raises(ValidationError):
        Settings(**(ENV | {'issuer':'http://auth.example'}))

def test_public_health_and_auth_challenge():
    client = TestClient(create_app(Settings(**ENV)))
    assert client.get('/health').json() == {'status':'ok'}
    assert client.get('/api/v1/auth/me').status_code == 401
    response = client.post('/mcp', json={})
    assert response.status_code == 401
    assert 'resource_metadata=' in response.headers['www-authenticate']
    metadata = client.get('/.well-known/oauth-protected-resource/mcp').json()
    assert metadata['resource'] == ENV['audience']
    assert metadata['authorization_servers'] == [ENV['issuer']]
    assert client.get('/api/v1/projects').status_code == 404

def test_authenticated_response_not_cached(monkeypatch):
    from s3geo_public.auth import Principal, TokenValidator
    from uuid import uuid4
    monkeypatch.setattr(TokenValidator, 'validate', lambda self, token:
        Principal(uuid4(), 'alice', ENV['issuer'], frozenset({'projects:read'})))
    client = TestClient(create_app(Settings(**ENV)))
    response = client.get('/api/v1/auth/me', headers={'Authorization':'Bearer test'})
    assert response.status_code == 200
    assert response.headers['cache-control'] == 'no-store'
