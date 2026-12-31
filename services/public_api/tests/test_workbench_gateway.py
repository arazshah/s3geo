import json
from uuid import uuid4
import pytest
from test_web_auth import web, login

BASE='/api/spatial'


def signed(web):
    client,store=web;login(client)
    me=client.get('/api/v1/auth/me').json()
    return client,store,me,{'Origin':'https://mcp.s3geo.com','X-CSRF-Token':me['csrf_token']}


def project(client,headers):
    response=client.post(BASE+'/projects',json={'name':'Personal map','description':'Survey'},headers=headers)
    assert response.status_code==200,response.text
    return response.json()['project_id']


def upload(client,headers,pid):
    data={'type':'FeatureCollection','features':[{'type':'Feature','properties':{'name':'one'},'geometry':{'type':'Point','coordinates':[51,35]}}]}
    response=client.post(BASE+'/uploads/vector',data={'project_id':pid},files={'file':('one.geojson',json.dumps(data).encode(),'application/geo+json')},headers=headers)
    assert response.status_code==200,response.text
    return response.json(),data


def test_original_ui_project_upload_preview_and_stream_download(web):
    client,store,me,headers=signed(web);pid=project(client,headers)
    item,data=upload(client,headers,pid);uid=item['upload_id']
    assert item['kind']=='vector' and 'storage_key' not in json.dumps(item)
    assert client.get(BASE+'/projects/'+pid).json()['uploads']==[uid]
    assert client.get(BASE+'/uploads').json()[0]['upload_id']==uid
    preview=client.get(BASE+'/data-sources/'+uid+'/preview')
    assert preview.status_code==200
    assert preview.json()['preview']['sample_geojson']==data
    response=client.get(BASE+'/uploads/'+uid+'/file')
    assert json.loads(response.content)==data
    assert response.headers['content-disposition'].startswith('attachment')
    assert response.headers['cache-control']=='no-store'


def test_gateway_session_csrf_and_cross_owner_denial(web):
    client,store,me,headers=signed(web);pid=project(client,headers)
    assert client.post(BASE+'/projects',json={'name':'No CSRF'}).status_code==403
    assert client.post(BASE+'/projects',json={'name':'Wrong CSRF'},headers={**headers,'X-CSRF-Token':'wrong'}).status_code==403
    other=store.create_resource(str(uuid4()),'project',{'name':'private'})
    assert client.get(BASE+'/projects/'+str(other['id'])).status_code==404
    client.post('/api/v1/auth/logout',headers=headers)
    assert client.get(BASE+'/projects').status_code==401
    assert client.post(BASE+'/uploads/vector',files={'file':('bad.geojson',b'not-json')}).status_code==401


@pytest.mark.parametrize('method,path,body',[
    ('PATCH','/plugins/buffer_analysis',{'enabled':False}),
    ('PUT','/plugins/buffer_analysis/config',{'parsed':{}}),
    ('GET','/plugins/buffer_analysis/config',None),
    ('GET','/weights',None),('POST','/weights/save',None),
    ('POST','/settings/llm/smoke-test',None),
    ('POST','/data-sources/url',{'url':'http://169.254.169.254/'}),
    ('POST','/connectors/preview',{'capability':'unsafe'}),
])
def test_global_and_external_routes_fail_closed(web,method,path,body):
    client,store,me,headers=signed(web)
    response=client.request(method,BASE+path,json=body,headers=headers)
    assert response.status_code==403,response.text
    assert 'secret' not in response.text.lower()


def test_query_rejects_browser_identity_inline_data_and_other_project(web):
    client,store,me,headers=signed(web);pid=project(client,headers);item,_=upload(client,headers,pid)
    payload={'query':'Calculate area','request_id':'same','inputs':{'vector_ref':item['upload_id']},'metadata':{'project_id':pid},'user_context':{'tenant_id':str(uuid4())}}
    assert client.post(BASE+'/query',json={**payload,'inputs':{'vector':{'type':'FeatureCollection','features':[]}}},headers=headers).status_code==422
    foreign=store.create_resource(str(uuid4()),'project',{'name':'not mine'})
    assert client.post(BASE+'/query',json={**payload,'metadata':{'project_id':str(foreign['id'])}},headers=headers).status_code==404


def test_query_uses_existing_queue_result_and_idempotency(web,monkeypatch):
    client,store,me,headers=signed(web);pid=project(client,headers);item,_=upload(client,headers,pid)
    # The API really submits to Postgres. This callback acts as a local worker,
    # not as a substitute for gateway auth/CSRF/storage/ownership.
    from s3geo_public import workbench_gateway as gateway
    def complete(owner,id):
        claimed=store.claim();assert str(claimed['id'])==str(id)
        store.finish(id,result={'summary':'Completed','artifacts':[]})
    monkeypatch.setattr(gateway,'wait_for_job',lambda store_,owner,id,seconds: (complete(owner,id),store.job(owner,id))[1] if store.job(owner,id)['status']=='queued' else store.job(owner,id))
    payload={'query':'Calculate area','request_id':'same-request','inputs':{'vector_ref':item['upload_id']},'metadata':{'project_id':pid},'user_context':{'tenant_id':'ignored'}}
    first=client.post(BASE+'/query',json=payload,headers=headers)
    assert first.status_code==200,first.text
    rid=first.json()['request_id'];assert first.json()['status']=='succeeded'
    assert client.post(BASE+'/query',json=payload,headers=headers).json()['request_id']==rid
    assert len(client.get(BASE+'/requests').json())==1
    assert client.get(BASE+'/requests/'+rid).json()['production_response']['answer']=='Completed'
    assert client.get(BASE+'/requests/'+rid+'/outputs').json()['files']==[]
    assert client.get(BASE+'/requests/'+rid+'/map-layers').json()['layers']==[]
    assert client.get(BASE+'/requests/'+str(uuid4())).status_code==404


def test_gateway_covers_every_upstream_method_path_with_explicit_policy(web):
    from pathlib import Path
    client,store,me,headers=signed(web)
    inventory=json.loads((Path(__file__).resolve().parents[3]/'docs/verification/core-0.8.0/adapter-matrix.json').read_text())
    import re
    normalize=lambda x:re.sub(r'\{[^}]+\}','{}',x)
    routes={(method,normalize(route.path)) for route in client.app.routes if hasattr(route,'methods') for method in route.methods}
    # Include lazy router expansion through OpenAPI.
    routes|={(method.upper(),normalize(path)) for path,value in client.app.openapi()['paths'].items() for method in value}
    for row in inventory['routes']:
        assert (row['method'],normalize(BASE+row['path'])) in routes,row


def test_preview_capacity_is_enforced_before_parsing(web):
    from s3geo_public.plan_preview import preview_slots
    client,store,me,headers=signed(web);pid=project(client,headers);item,_=upload(client,headers,pid)
    with preview_slots(store,me['user_id']):
        response=client.get(BASE+'/data-sources/'+item['upload_id']+'/preview')
    assert response.status_code==409


def test_original_gateway_executes_real_core_centroid_and_reads_durable_artifacts(web,monkeypatch):
    from pathlib import Path
    from s3geo_public import workbench_gateway as gateway
    from s3geo_public.core_adapter import execute
    from s3geo_public.worker import write_artifacts
    from s3geo_public.storage import StorageService
    client,store,me,headers=signed(web);pid=project(client,headers);item,_=upload(client,headers,pid)
    settings=client.app.state.settings
    for name,value in {'DATABASE_URL':store.url,'RUNTIME_DIR':settings.runtime_dir,'ISSUER':settings.issuer,'AUDIENCE':settings.audience}.items():monkeypatch.setenv('S3GEO_'+name,value)
    def run(store_,owner,id,seconds):
        job=store.claim();assert job['id']==id
        root=Path(settings.runtime_dir)/'tenants'/owner/'jobs'/str(id);root.mkdir(parents=True)
        result=execute(job,root)
        files=write_artifacts(result,root);storage=StorageService(settings)
        artifacts=[dict(storage.persist(owner,root/name,category='jobs'),name=name) for name in files]
        store.finish(id,result={'summary':'Centroids completed','artifacts':artifacts})
        return store.job(owner,id)
    monkeypatch.setattr(gateway,'wait_for_job',run)
    result=client.post(BASE+'/query',json={'query':'Find centroid','request_id':'real-core','inputs':{'vector_ref':item['upload_id']},'metadata':{'project_id':pid}},headers=headers)
    assert result.status_code==200,result.text
    response=result.json();rid=response['request_id']
    assert response['geojson']['features'][0]['geometry']['coordinates']==pytest.approx([51,35],abs=1e-5)
    files=client.get(BASE+'/requests/'+rid+'/outputs').json()['files']
    assert any(f['filename']=='output.geojson' for f in files)
    binary=client.get(BASE+'/requests/'+rid+'/outputs/files/output.geojson')
    assert binary.status_code==200
    assert json.loads(binary.content)['type']=='FeatureCollection'
    assert 'storage_key' not in result.text


def test_verified_ui_shell_keeps_original_assets_and_separate_bootstrap(web):
    import os
    from s3geo_public.workbench_ui import attach
    client,store=web
    path=os.getenv('S3GEO_TEST_WORKBENCH_ARTIFACT')
    if not path:pytest.skip('verified frontend archive required')
    client.app.state.settings.workbench_artifact_dir=path
    from s3geo_public.app import create_app
    from fastapi.testclient import TestClient
    client=TestClient(create_app(client.app.state.settings),base_url='https://mcp.s3geo.com')
    shell=client.get('/live')
    assert shell.status_code==200
    assert 's3geo-workbench-entry' in shell.text and '/host/workbench-bootstrap.js' in shell.text
    assert 'X-API-Key' not in shell.text
    csp=shell.headers['content-security-policy']
    assert 'https://*.tile.openstreetmap.org' in csp
    assert 'https://*.basemaps.cartocdn.com' in csp
    script=client.get('/host/workbench-bootstrap.js')
    assert script.status_code==200
    assert '/api/spatial' in script.text and "target = '_blank'" in script.text
    assert 'scopedHistory' in script.text
    assert 'listHistory' in script.text
    assert 'Sign in to S3Geo' in script.text


def test_scoped_history_rejects_foreign_projects(web):
    client, store, me, headers = signed(web)
    own = client.post(BASE+'/projects', json={'name':'History','description':''}, headers=headers).json()['project_id']
    assert client.get(BASE+'/history', params={'project_id':own}).json() == {'items':[], 'next_cursor':None}
    assert client.get(BASE+'/history', params={'project_id':str(uuid4())}).status_code == 404
    assert client.get(BASE+'/history', params={'project_id':own,'cursor':-1}).status_code == 422


def test_plugin_inventory_matches_upstream_objects_and_real_policy(web):
    from s3geo_public.admin_store import AdminStore
    client,store,me,headers=signed(web)
    rows=client.get(BASE+'/plugins').json()
    centroid=next(r for r in rows if r['plugin_id']=='extract_centroids')
    assert centroid['capabilities'][0]['name']=='extract_centroids'
    assert set(centroid['capabilities'][0])=={'name','required_inputs','output_kind'}
    assert centroid['enabled'] is True
    disabled=next(r for r in rows if r['plugin_id']=='calculate_ndvi')
    assert disabled['enabled'] is False
    assert disabled['skipped_error']
    admin=AdminStore(store);admin.bootstrap_owner(me['user_id'])
    admin.write_settings(me['user_id'],'capabilities',0,{'enabled':[]},'Test policy denials')
    rows=client.get(BASE+'/plugins').json()
    assert all(not row['enabled'] for row in rows)

def test_gateway_natural_language_submits_planned_job_with_trusted_owner_and_idempotency(web,monkeypatch):
    from s3geo_public.admin_store import AdminStore
    from s3geo_public import workbench_gateway as gateway
    client,store,me,headers=signed(web);pid=project(client,headers);item,_=upload(client,headers,pid)
    admin=AdminStore(store);admin.bootstrap_owner(me['user_id'])
    admin.write_settings(me['user_id'],'execution',0,{'llm_enabled':True,'model_requests_per_day':2},'Enable bounded planning')
    client.app.state.settings.llm_api_key='fixture-only'
    def run(store_,owner,id,seconds):
        claimed=store.claim();assert str(claimed['owner_id'])==me['user_id']
        assert claimed['body']['operation']=='planned'
        assert claimed['body']['dataset_ids']==[item['upload_id']]
        store.finish(id,result={'summary':'Planned analysis completed','artifacts':[]})
        return store.job(owner,id)
    monkeypatch.setattr(gateway,'wait_for_job',run)
    payload={'query':'Find the nearest features within 500 meters then rank by distance','request_id':'planned-request','inputs':{'vector_ref':item['upload_id']},'project_id':pid,'user_context':{'owner_id':str(uuid4())}}
    response=client.post(BASE+'/query',json=payload,headers=headers)
    assert response.status_code==200,response.text
    rid=response.json()['request_id']
    monkeypatch.setattr(gateway,'wait_for_job',lambda store_,owner,id,seconds:store.job(owner,id))
    assert client.post(BASE+'/query',json=payload,headers=headers).json()['request_id']==rid
    assert client.get(BASE+'/requests/'+rid).json()['production_response']['answer']=='Planned analysis completed'

def test_gateway_replay_keeps_original_job_after_policy_change(web,monkeypatch):
    from s3geo_public.admin_store import AdminStore
    from s3geo_public import workbench_gateway as gateway
    client,store,me,headers=signed(web);pid=project(client,headers);item,_=upload(client,headers,pid)
    def run(store_,owner,id,seconds):
        if store.job(owner,id)['status']=='queued':store.claim();store.finish(id,result={'summary':'Done','artifacts':[]})
        return store.job(owner,id)
    monkeypatch.setattr(gateway,'wait_for_job',run)
    payload={'query':'Find centroid','request_id':'stable-policy','inputs':{'vector_ref':item['upload_id']},'project_id':pid}
    first=client.post(BASE+'/query',json=payload,headers=headers)
    assert first.status_code==200
    admin=AdminStore(store);admin.bootstrap_owner(me['user_id'])
    admin.write_settings(me['user_id'],'execution',0,{'llm_enabled':True},'Change policy')
    client.app.state.settings.llm_api_key='fixture'
    second=client.post(BASE+'/query',json=payload,headers=headers)
    assert second.status_code==200,second.text
    assert first.json()['request_id']==second.json()['request_id']
    assert client.post(BASE+'/query',json={**payload,'query':'Different request'},headers=headers).status_code==409

def test_runtime_and_plugin_inventory_show_configured_planned_execution(web):
    from s3geo_public.admin_store import AdminStore
    client,store,me,headers=signed(web)
    admin=AdminStore(store);admin.bootstrap_owner(me['user_id'])
    admin.write_settings(me['user_id'],'execution',0,{'llm_enabled':True,'model_requests_per_day':7},'Enable planning')
    client.app.state.settings.llm_api_key='never-expose-this-key'
    runtime=client.get(BASE+'/settings/runtime')
    assert runtime.json()['llm']['configured'] is True
    assert runtime.json()['llm']['daily_request_limit']==7
    assert 'never-expose' not in runtime.text
    rows=client.get(BASE+'/plugins').json()
    assert next(row for row in rows if row['plugin_id']=='find_nearest_neighbors')['enabled'] is True
