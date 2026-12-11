from test_web_auth import web
import os
from uuid import uuid4
import pytest
from fastapi import HTTPException
from starlette.requests import Request
from s3geo_public.admin import admin_identity
from s3geo_public.admin_settings import validate_section
from s3geo_public.admin_store import AdminStore
from s3geo_public.store import Store, Conflict


def test_analysis_tokens_cannot_admin():
    request=Request({'type':'http','headers':[]})
    with pytest.raises(HTTPException) as exc:
        admin_identity(object(),object(),request,object())
    assert exc.value.status_code == 403


def test_settings_reject_credentials_and_unknown_fields():
    with pytest.raises(ValueError):validate_section('storage',{'secret_key':'no'})
    with pytest.raises(ValueError):validate_section('execution',{'timeout_seconds':0})


def test_owner_protection_and_revisions():
    url=os.getenv('S3GEO_TEST_DATABASE_URL')
    if not url:pytest.skip('PostgreSQL required')
    store=Store(url);store.migrate();admin=AdminStore(store);owner=uuid4()
    admin.bootstrap_owner(owner)
    with pytest.raises(Conflict):admin.change_user(owner,owner,role='member',reason='test')
    with pytest.raises(Conflict):admin.change_user(owner,owner,disabled=True,reason='test')
    with pytest.raises(Conflict):store.disable(owner)
    value=validate_section('execution',{'timeout_seconds':30})
    assert admin.write_settings(owner,'execution',0,value,'test')['revision']==1
    with pytest.raises(Conflict):admin.write_settings(owner,'execution',0,value,'stale')


def test_member_and_mfa_denied():
    from types import SimpleNamespace
    class Roles:
        def connection(self):raise AssertionError('Use patched role lookup')
    from unittest.mock import patch
    request=Request({'type':'http','headers':[]})
    request.state.auth_method='browser_session'
    user=SimpleNamespace(user_id=uuid4())
    with patch.object(AdminStore,'role',return_value='member'):
        with pytest.raises(HTTPException):admin_identity(SimpleNamespace(admin_require_mfa=False),Roles(),request,user)
    with patch.object(AdminStore,'role',return_value='owner'):
        with pytest.raises(HTTPException):admin_identity(SimpleNamespace(admin_require_mfa=True),Roles(),request,user)
        request.state.mfa_verified=True
        assert admin_identity(SimpleNamespace(admin_require_mfa=True),Roles(),request,user)['role']=='owner'


def test_settings_write_checks_database_authority():
    url=os.getenv('S3GEO_TEST_DATABASE_URL')
    if not url:pytest.skip('PostgreSQL required')
    store=Store(url);store.migrate();admin=AdminStore(store);member=uuid4()
    with store.connection() as c:c.execute('INSERT INTO users(id) VALUES (%s)',(member,))
    with pytest.raises(PermissionError):admin.write_settings(member,'execution',0,{},'unauthorized')
    assert all(s['revision']==0 for s in admin.settings())


def test_operator_cannot_write_settings_or_roles():
    from types import SimpleNamespace
    from unittest.mock import patch
    from fastapi import FastAPI,Request
    from fastapi.testclient import TestClient
    from s3geo_public.admin import routes
    app=FastAPI()
    @app.middleware('http')
    async def session(request,call_next):
        request.state.auth_method='browser_session';request.state.mfa_verified=True
        return await call_next(request)
    app.include_router(routes(SimpleNamespace(admin_require_mfa=True),object(),lambda:SimpleNamespace(user_id=uuid4())))
    with patch.object(AdminStore,'role',return_value='operator'),TestClient(app) as client:
        assert client.get('/api/v1/admin/me').json()['role']=='operator'
        assert client.put('/api/v1/admin/settings/execution',json={'expected_revision':0,'value':{},'reason':'test'}).status_code==403
        assert client.patch('/api/v1/admin/users/'+str(uuid4()),json={'role':'owner','reason':'test'}).status_code==403


def test_audit_preserves_revisions_without_setting_payload():
    url=os.getenv('S3GEO_TEST_DATABASE_URL')
    if not url:pytest.skip('PostgreSQL required')
    store=Store(url);store.migrate();admin=AdminStore(store);owner=uuid4();admin.bootstrap_owner(owner)
    admin.write_settings(owner,'website',0,{'announcement':'First release'},'publish announcement')
    admin.write_settings(owner,'website',1,{'announcement':'Updated release'},'correct announcement')
    assert next(s for s in admin.settings() if s['section']=='website')['revision']==2
    events=[e for e in admin.events() if e['action']=='write_settings']
    assert {e['revision'] for e in events}=={1,2}
    assert all('announcement' in e['details']['changed_fields'] for e in events)
    assert 'First release' not in str(events)
    with store.connection() as c:
        assert c.execute("SELECT count(*) AS n FROM admin_settings WHERE section='website'").fetchone()['n']==2


def test_real_browser_session_csrf_and_pat_admin_denial(web):
    from test_web_auth import login
    client,store=web;login(client)
    me=client.get('/api/v1/auth/me').json()
    AdminStore(store).bootstrap_owner(me['user_id'])
    # Existing fixture deliberately has no MFA assurance.
    assert client.get('/api/v1/admin/me').status_code==403
    client.app.state.settings.admin_require_mfa=False
    assert client.get('/api/v1/admin/me').status_code==200
    body={'expected_revision':0,'value':{'timeout_seconds':30},'reason':'bounded execution'}
    assert client.put('/api/v1/admin/settings/execution',json=body).status_code==403
    headers={'Origin':'https://mcp.s3geo.com','X-CSRF-Token':me['csrf_token']}
    assert client.put('/api/v1/admin/settings/execution',json=body,headers=headers).status_code==200
    key,_=store.issue_token(me['user_id'],'analysis',['analysis:run'],1,'x'*32)
    assert client.get('/api/v1/admin/me',headers={'Authorization':'Bearer '+key}).status_code==403


def test_concurrent_owner_demotions_leave_one_owner():
    from concurrent.futures import ThreadPoolExecutor
    url=os.getenv('S3GEO_TEST_DATABASE_URL')
    if not url:pytest.skip('PostgreSQL required')
    store=Store(url);store.migrate();admin=AdminStore(store);first,second=uuid4(),uuid4();admin.bootstrap_owner(first)
    with store.connection() as c:c.execute("INSERT INTO users(id,role) VALUES (%s,'owner')",(second,))
    def demote(owner):
        try:admin.change_user(owner,owner,role='member',reason='step down');return 'changed'
        except Conflict:return 'protected'
    with ThreadPoolExecutor(max_workers=2) as pool:outcomes=list(pool.map(demote,[first,second]))
    assert sorted(outcomes)==['changed','protected']
    assert sum(admin.role(owner)=='owner' for owner in [first,second])==1


def test_storage_connection_failure_is_redacted_and_audited(web):
    from test_web_auth import login
    from unittest.mock import patch
    client,store=web;login(client);me=client.get('/api/v1/auth/me').json()
    AdminStore(store).bootstrap_owner(me['user_id']);client.app.state.settings.admin_require_mfa=False
    headers={'Origin':'https://mcp.s3geo.com','X-CSRF-Token':me['csrf_token']}
    with patch('s3geo_public.storage.StorageService.test_connection',side_effect=RuntimeError('credential-secret-value')):
        response=client.post('/api/v1/admin/storage/test',json={'reason':'check profile'},headers=headers)
    assert response.status_code==502
    assert 'credential-secret-value' not in response.text
    event=AdminStore(store).events()[0]
    assert event['outcome']=='failure'
    assert 'credential-secret-value' not in str(event)


def test_execution_model_is_validated_without_provider_trust_overrides():
    assert validate_section('execution',{})['model']=='gpt-4o-mini'
    assert validate_section('execution',{'model':'openai/gpt-4.1-mini:2025-04-14'})['model']=='openai/gpt-4.1-mini:2025-04-14'
    for value in ('','x'*101,'https://evil.example/model','../secret','model\nheader','model?api_key=secret'):
        with pytest.raises(ValueError):validate_section('execution',{'model':value})
    for key in ('provider','base_url','api_key','secret_ref','issuer','jwks_url'):
        with pytest.raises(ValueError):validate_section('execution',{key:'untrusted'})


def test_user_quota_override_enforced_and_reset():
    from s3geo_public.store import QuotaExceeded
    url=os.getenv('S3GEO_TEST_DATABASE_URL')
    if not url:pytest.skip('PostgreSQL required')
    store=Store(url);store.migrate();admin=AdminStore(store);owner,member=uuid4(),uuid4();admin.bootstrap_owner(owner)
    store.reserve(member,0)
    admin.change_user(owner,member,quota_bytes=1048576,reason='small allocation')
    assert next(u for u in admin.users() if u['id']==member)['quota_bytes']==1048576
    with pytest.raises(QuotaExceeded):store.reserve(member,1048577,limit=2097152)
    with pytest.raises(QuotaExceeded):store.reserve(member,1048576,limit=1048575)
    admin.change_user(owner,member,quota_bytes=None,reason='reset allocation')
    store.reserve(member,1048577,limit=2097152)
    assert next(u for u in admin.users() if u['id']==member)['quota_bytes'] is None


def test_quota_patch_distinguishes_omitted_from_null(web):
    from test_web_auth import login
    client,store=web;login(client);me=client.get('/api/v1/auth/me').json()
    AdminStore(store).bootstrap_owner(me['user_id']);client.app.state.settings.admin_require_mfa=False
    target=uuid4();store.reserve(target,0)
    headers={'Origin':'https://mcp.s3geo.com','X-CSRF-Token':me['csrf_token']}
    path='/api/v1/admin/users/'+str(target)
    assert client.patch(path,json={'quota_bytes':1048576,'reason':'set quota'},headers=headers).status_code==200
    assert client.patch(path,json={'disabled':False,'reason':'enable account'},headers=headers).status_code==200
    assert next(u for u in AdminStore(store).users() if u['id']==target)['quota_bytes']==1048576
    assert client.patch(path,json={'quota_bytes':None,'reason':'reset quota'},headers=headers).status_code==200
    assert next(u for u in AdminStore(store).users() if u['id']==target)['quota_bytes'] is None
    assert client.patch(path,json={'quota_bytes':1,'reason':'invalid quota'},headers=headers).status_code==422


def test_upload_policy_cannot_exceed_transport_limit():
    with pytest.raises(ValueError):validate_section('storage',{'max_upload_bytes':104857601})
    assert validate_section('storage',{'max_upload_bytes':104857600})['max_upload_bytes']==104857600
