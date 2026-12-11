import os
from uuid import uuid4
import pytest
from fastapi.testclient import TestClient
from cryptography.fernet import Fernet
from s3geo_public.app import create_app
from s3geo_public.settings import Settings
from s3geo_public.store import Store
from s3geo_public.auth import Principal

@pytest.fixture
def web(monkeypatch,tmp_path):
    url=os.getenv('S3GEO_TEST_DATABASE_URL')
    if not url:pytest.skip('isolated PostgreSQL required')
    store=Store(url);store.migrate()
    settings=Settings(issuer='https://auth.s3geo.com/realms/s3geo',audience='https://mcp.s3geo.com/mcp',
        database_url=url,session_key=Fernet.generate_key().decode(),token_pepper='x'*32,
        web_client_id='s3geo-web',web_client_secret='client-secret',runtime_dir=str(tmp_path))
    app=create_app(settings)
    monkeypatch.setattr(app.state.oidc,'revoke',lambda token:None)
    p=Principal(uuid4(),'alice',settings.issuer,frozenset(['projects:read','datasets:read','analysis:run','analysis:preview','results:read']))
    monkeypatch.setattr(app.state.oidc,'exchange',lambda **kw: {'access_token':'test-access','refresh_token':'test-refresh','id_token':'test-id'})
    monkeypatch.setattr(app.state.oidc,'verify_id',lambda token,nonce:None)
    monkeypatch.setattr(app.state.validator,'validate',lambda token:p)
    return TestClient(app,base_url='https://mcp.s3geo.com'),store

def login(client):
    from urllib.parse import urlparse,parse_qs
    r=client.get('/api/v1/auth/login?return_to=/account',follow_redirects=False)
    assert r.status_code==302
    params=parse_qs(urlparse(r.headers['location']).query)
    assert params['code_challenge_method']==['S256']
    r=client.get('/api/v1/auth/callback',params={'state':params['state'][0],'code':'code'},follow_redirects=False)
    assert r.status_code==303
    return params

def test_login_session_csrf_logout(web):
    client,store=web
    params=login(client)
    me=client.get('/api/v1/auth/me')
    assert me.status_code==200
    assert 'access_token' not in me.text
    csrf=me.json()['csrf_token']
    assert client.post('/api/v1/auth/logout').status_code==403
    headers={'Origin':'https://mcp.s3geo.com','X-CSRF-Token':csrf}
    assert client.post('/api/v1/auth/logout',headers=headers).status_code==200
    assert client.get('/api/v1/auth/me').status_code==401
    assert client.get('/api/v1/auth/callback',params={'state':params['state'][0],'code':'code'}).status_code==400

def test_account_token_and_cross_user_api(web):
    client,store=web
    login(client)
    me=client.get('/api/v1/auth/me').json()
    headers={'Origin':'https://mcp.s3geo.com','X-CSRF-Token':me['csrf_token']}
    made=client.post('/api/v1/projects',json={'name':'تهران'},headers=headers)
    assert made.status_code==201
    id=made.json()['id']
    other=store.create_resource(str(uuid4()),'project',{'name':'private'})
    assert client.get('/api/v1/projects/'+str(other['id'])).status_code==404
    assert client.get('/api/v1/projects/'+id).status_code==200
    r=client.post('/api/v1/account/tokens',json={'name':'one','scopes':['projects:read']},headers=headers)
    assert r.status_code==201
    key=r.json()['token']
    assert key not in client.get('/api/v1/account/tokens').text
    assert client.get('/api/v1/projects',headers={'Authorization':'Bearer '+key}).status_code==200

def test_read_only_pat_cannot_manage_credentials_and_all_private_responses_no_store(web):
    client,store=web;login(client)
    me=client.get('/api/v1/auth/me').json()
    headers={'Origin':'https://mcp.s3geo.com','X-CSRF-Token':me['csrf_token']}
    token=client.post('/api/v1/account/tokens',json={'name':'reader','scopes':['projects:read']},headers=headers)
    assert token.headers['cache-control']=='no-store'
    key=token.json()['token']
    assert client.get('/api/v1/account/tokens',headers={'Authorization':'Bearer '+key}).status_code==403
