import json
from test_web_auth import web,login
from s3geo_public.admin_store import AdminStore


def owner(web):
    client,store=web;login(client);me=client.get('/api/v1/auth/me').json()
    AdminStore(store).bootstrap_owner(me['user_id'])
    client.app.state.settings.admin_require_mfa=False
    return client,store,{'Origin':'https://mcp.s3geo.com','X-CSRF-Token':me['csrf_token']}


def test_provider_secrets_are_write_only_encrypted_and_revisioned(web):
    client,store,headers=owner(web)
    payload={'expected_revision':0,'reason':'Configure central provider','value':{'base_url':'https://api.example.com/v1','model':'example-model','api_key':'secret-fixture-not-a-real-key'}}
    response=client.put('/api/v1/admin/integrations/llm',json=payload,headers=headers)
    assert response.status_code==200,response.text
    assert 'secret-fixture-not-a-real-key' not in response.text
    listed=client.get('/api/v1/admin/integrations').json()
    assert next(x for x in listed if x['section']=='llm')['configured_secrets']==['api_key']
    with store.connection() as c:
        raw=c.execute('SELECT ciphertext FROM integration_settings').fetchall()
    assert 'secret-fixture-not-a-real-key' not in json.dumps(raw)
    payload['value']['api_key']='';payload['expected_revision']=1
    assert client.put('/api/v1/admin/integrations/llm',json=payload,headers=headers).status_code==200
    assert client.put('/api/v1/admin/integrations/llm',json=payload,headers=headers).status_code==409
    assert 'secret-fixture-not-a-real-key' not in client.get('/api/v1/admin/audit').text


def test_integration_settings_require_owner_and_csrf(web):
    client,store=web;login(client)
    assert client.get('/api/v1/admin/integrations').status_code==403
    client,store,headers=owner_without_second_login(client,store)
    assert client.put('/api/v1/admin/integrations/smtp',json={'expected_revision':0,'reason':'Test config','value':{'host':'smtp.example.com','port':587,'from_email':'mail@example.com'}},headers={}).status_code==403


def owner_without_second_login(client,store):
    me=client.get('/api/v1/auth/me').json();AdminStore(store).bootstrap_owner(me['user_id']);client.app.state.settings.admin_require_mfa=False
    return client,store,{'Origin':'https://mcp.s3geo.com','X-CSRF-Token':me['csrf_token']}


def test_changing_provider_endpoint_requires_an_explicit_new_key(web):
    client,store,headers=owner(web)
    body={'expected_revision':0,'reason':'Set original provider','value':{'base_url':'https://api.example.com/v1','model':'test','api_key':'test-original-secret'}}
    assert client.put('/api/v1/admin/integrations/llm',json=body,headers=headers).status_code==200
    body.update(expected_revision=1);body['value'].update(base_url='https://other.example.com/v1',api_key='')
    assert client.put('/api/v1/admin/integrations/llm',json=body,headers=headers).status_code==422


def test_s3_panel_profiles_keep_old_object_credentials_immutable(web,tmp_path):
    from s3geo_public.storage import StorageService
    client,store,headers=owner(web)
    body={'expected_revision':0,'reason':'Configure object storage','value':{'endpoint_url':'https://first.example.com','bucket':'personal','access_key_id':'fixture-access','secret_access_key':'fixture-secret'}}
    response=client.put('/api/v1/admin/integrations/s3',json=body,headers=headers)
    assert response.status_code==200,response.text
    service=StorageService(client.app.state.settings)
    source=tmp_path/'input.geojson';source.write_text('{}')
    first=service.prepare(client.get('/api/v1/auth/me').json()['user_id'],source)
    assert first['storage_profile']=='admin-s3-v1'
    body['expected_revision']=1;body['value'].update(endpoint_url='https://second.example.com',access_key_id='new-access',secret_access_key='new-secret')
    assert client.put('/api/v1/admin/integrations/s3',json=body,headers=headers).status_code==200
    assert service._profile(first['storage_profile'])['endpoint_url']=='https://first.example.com'
    assert service._profile()['endpoint_url']=='https://second.example.com'


def test_smtp_connection_test_uses_tls_and_reports_identity_sync_pending(web,monkeypatch):
    client,store,headers=owner(web)
    payload={'expected_revision':0,'reason':'Configure mail service','value':{'host':'smtp.example.com','port':587,'username':'mailer','password':'fixture-smtp-secret','from_email':'mail@example.com'}}
    assert client.put('/api/v1/admin/integrations/smtp',json=payload,headers=headers).status_code==200
    calls=[]
    class SMTP:
        def __init__(self,*args,**kwargs):pass
        def __enter__(self):return self
        def __exit__(self,*args):pass
        def starttls(self,**kwargs):calls.append('tls')
        def ehlo(self):pass
        def login(self,username,password):calls.append('login');assert password=='fixture-smtp-secret'
    monkeypatch.setattr('smtplib.SMTP',SMTP)
    response=client.post('/api/v1/admin/integrations/smtp/test',json={'reason':'Verify SMTP connection'},headers=headers)
    assert response.status_code==200,response.text
    assert calls==['tls','login']
    assert response.json()['identity_email_ready'] is False
    assert 'fixture-smtp-secret' not in response.text


def test_changing_smtp_destination_cannot_reuse_old_password(web):
    client,store,headers=owner(web)
    body={'expected_revision':0,'reason':'Set original mail server','value':{'host':'smtp.example.com','port':587,'username':'mailer','password':'old-mail-secret','from_email':'mail@example.com'}}
    assert client.put('/api/v1/admin/integrations/smtp',json=body,headers=headers).status_code==200
    body['expected_revision']=1;body['value'].update(host='other.example.com',password='')
    assert client.put('/api/v1/admin/integrations/smtp',json=body,headers=headers).status_code==422


def test_identity_sync_requires_owner_csrf_revision_and_hides_credentials(web,monkeypatch):
    from s3geo_public.integrations import IntegrationStore
    client,store,headers=owner(web)
    actor=client.get('/api/v1/auth/me').json()['user_id']
    vault=IntegrationStore(store,client.app.state.settings.session_key)
    vault.write(actor,'identity',0,{'issuer':client.app.state.settings.issuer,'client_id':'limited-smtp','client_secret':'private-service-secret'},'Operator bootstrap')
    assert 'private-service-secret' not in client.get('/api/v1/admin/integrations').text
    assert 'identity' not in [r['section'] for r in client.get('/api/v1/admin/integrations').json()]
    assert client.put('/api/v1/admin/integrations/identity',headers=headers,json={'expected_revision':1,'value':{},'reason':'Unauthorized destination'}).status_code==422
    smtp={'host':'smtp.example.com','username':'mail','password':'private-mail-secret','from_email':'mail@example.com'}
    vault.write(actor,'smtp',0,smtp,'Mail setup')
    calls=[]
    monkeypatch.setattr('s3geo_public.identity_integration.KeycloakSMTP.apply',lambda self,credentials,value:calls.append((credentials,value)))
    body={'expected_revision':1,'value':{},'reason':'Apply mail to identity'}
    assert client.post('/api/v1/admin/integrations/smtp/sync',json=body).status_code==403
    body['expected_revision']=0
    assert client.post('/api/v1/admin/integrations/smtp/sync',headers=headers,json=body).status_code==409
    assert not calls
    body['expected_revision']=1
    response=client.post('/api/v1/admin/integrations/smtp/sync',headers=headers,json=body)
    assert response.status_code==200,response.text
    assert response.json()['identity_email_ready'] is True
    assert len(calls)==1
    assert 'private-service-secret' not in client.get('/api/v1/admin/audit').text
    assert next(r for r in vault.list() if r['section']=='smtp')['status']=='identity_smtp_synchronized_delivery_not_tested'


def test_runtime_import_retains_historical_storage_profiles(web):
    from s3geo_public.integration_bootstrap import import_runtime
    from s3geo_public.storage import StorageService
    client,store,headers=owner(web);settings=client.app.state.settings
    actor=client.get('/api/v1/auth/me').json()['user_id']
    settings.storage_backend='s3';settings.storage_profile='original-s3'
    settings.s3_endpoint_url='https://storage.example.com';settings.s3_bucket='original'
    settings.s3_access_key_id='old-access';settings.s3_secret_access_key='old-secret'
    settings.llm_api_key='model-secret'
    settings.storage_profiles_json=json.dumps({'older-s3':{'backend':'s3','endpoint_url':'https://older.example.com','bucket':'old-bucket','access_key_id':'older-access','secret_access_key':'older-secret'}})
    import_runtime(settings,store,actor)
    settings.storage_backend='local';settings.s3_access_key_id=None;settings.s3_secret_access_key=None;settings.storage_profile='local-v1';settings.storage_profiles_json='{}'
    service=StorageService(settings)
    assert service._profile('original-s3')['secret_access_key']=='old-secret'
    assert service._profile('older-s3')['secret_access_key']=='older-secret'
    assert service._profile()['profile_id']=='admin-s3-v1'
    with store.connection() as c:
        assert 'older-secret' not in json.dumps(c.execute("SELECT ciphertext FROM integration_settings WHERE section='legacy_s3'").fetchall())
    assert 'old-secret' not in client.get('/api/v1/admin/integrations').text
