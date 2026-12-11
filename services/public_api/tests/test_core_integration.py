import json,os
from uuid import uuid4
import pytest
from s3geo_public.store import Store
from s3geo_public.core_adapter import execute

def test_pinned_core_runs_on_owner_dataset(monkeypatch,tmp_path):
    url=os.getenv('S3GEO_TEST_DATABASE_URL')
    if not url:pytest.skip('isolated PostgreSQL required')
    store=Store(url);store.migrate();owner=str(uuid4())
    root=tmp_path/'tenants'/owner;root.mkdir(parents=True)
    data={'type':'FeatureCollection','features':[{'type':'Feature','geometry':{'type':'Polygon','coordinates':[[[0,0],[.01,0],[.01,.01],[0,.01],[0,0]]]},'properties':{'name':'one'}}]}
    (root/'data.geojson').write_text(json.dumps(data))
    project=store.create_resource(owner,'project',{'name':'test'})
    ds=store.create_resource(owner,'dataset',{'storage_key':'data.geojson'},project['id'])
    monkeypatch.setenv('S3GEO_DATABASE_URL',url);monkeypatch.setenv('S3GEO_RUNTIME_DIR',str(tmp_path))
    monkeypatch.setenv('S3GEO_ISSUER','https://auth.s3geo.com/realms/s3geo');monkeypatch.setenv('S3GEO_AUDIENCE','https://mcp.s3geo.com/mcp')
    result=execute({'id':uuid4(),'owner_id':owner,'body':{'dataset_ids':[str(ds['id'])],'query':'Calculate the area of each polygon'}},str(root/'job'))
    assert isinstance(result,dict)
    assert result.get('ok') is True, result
    assert str(tmp_path) not in json.dumps(result,default=str)
    from s3geo_public.worker import run_isolated
    result,error=run_isolated({'id':uuid4(),'owner_id':owner,'body':{'dataset_ids':[str(ds['id'])],'query':'مساحت قطعه را حساب کن'}},str(root/'isolated-job'),timeout=30)
    assert error is None
    assert result['ok'] is True
