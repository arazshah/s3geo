from types import SimpleNamespace
from urllib.parse import parse_qs, urlsplit

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from s3geo_public.web import routes


@pytest.mark.parametrize('return_to,fresh', [
    ('/admin', True), ('/admin/users', True),
    ('/account', False), ('/workspace', False),
    ('/administrator', False), ('https://untrusted.example/admin', False),
])
def test_admin_sign_in_refreshes_authentication_without_breaking_normal_sso(return_to, fresh):
    flows = []

    def create(value, seconds):
        flows.append(value)
        return 'opaque-flow-cookie'

    settings = SimpleNamespace(web_origins=['https://live.s3geo.com'], web_client_id='s3geo-web')
    app = FastAPI()
    app.include_router(routes(settings, SimpleNamespace(create=create),
                              SimpleNamespace(base='https://auth.s3geo.com/realms/s3geo/protocol/openid-connect'),
                              None, None))
    with TestClient(app, base_url='https://live.s3geo.com') as client:
        response = client.get('/api/v1/auth/login', params={'return_to': return_to}, follow_redirects=False)
    assert response.status_code == 302
    query = parse_qs(urlsplit(response.headers['location']).query)
    if fresh:
        assert query.get('prompt') == ['login']
        assert query.get('max_age') == ['0']
    else:
        assert 'prompt' not in query and 'max_age' not in query
    assert query['code_challenge_method'] == ['S256']
    assert query['redirect_uri'] == ['https://live.s3geo.com/api/v1/auth/callback']
    assert flows[0]['return_to'] == (return_to if return_to.startswith('/') else '/account')
    assert 'Secure' in response.headers['set-cookie'] and 'HttpOnly' in response.headers['set-cookie']
