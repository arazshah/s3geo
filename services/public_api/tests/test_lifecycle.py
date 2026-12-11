import os
from uuid import uuid4
import pytest
from s3geo_public.store import Store,Conflict,NotFound

def test_active_job_cannot_be_deleted_and_deleted_result_is_inaccessible():
    url=os.getenv('S3GEO_TEST_DATABASE_URL')
    if not url:pytest.skip('isolated PostgreSQL required')
    s=Store(url);s.migrate();owner=str(uuid4());p=s.create_resource(owner,'project',{'name':'one'})
    j=s.submit(owner,dict(project_id=str(p['id']),dataset_ids=[],query='test',idempotency_key='one'))
    with pytest.raises(Conflict):s.delete_job(owner,j['id'])
    with s.connection() as c:c.execute("UPDATE jobs SET status='failed' WHERE id=%s",(j['id'],))
    s.delete_job(owner,j['id'])
    with pytest.raises(NotFound):s.job(owner,j['id'])

def test_purge_is_dry_run_and_releases_quota_only_after_file_removal(tmp_path):
    from s3geo_public.maintenance import purge
    url=os.getenv('S3GEO_TEST_DATABASE_URL')
    if not url:pytest.skip('isolated PostgreSQL required')
    s=Store(url);s.migrate();owner=str(uuid4());p=s.create_resource(owner,'project',{'name':'one'})
    j=s.submit(owner,dict(project_id=str(p['id']),dataset_ids=[],query='test',idempotency_key='purge'))
    reservation=s.reserve(owner,100)
    with s.connection() as c:c.execute("UPDATE jobs SET status='failed',deleted_at=now()-interval '31 days',reservation_id=%s WHERE id=%s",(reservation,j['id']))
    root=tmp_path/'tenants'/owner/'jobs'/str(j['id']);root.mkdir(parents=True);(root/'partial').write_text('data')
    assert purge(s,tmp_path)
    assert root.exists()
    purge(s,tmp_path,True)
    assert not root.exists()
    with s.connection() as c:assert c.execute('SELECT state FROM reservations WHERE id=%s',(reservation,)).fetchone()['state']=='released'

def test_journal_recovery_removes_job_workspace_and_settles_exact_sizes(tmp_path,monkeypatch):
    from types import SimpleNamespace
    from psycopg.types.json import Jsonb
    from s3geo_public.maintenance import reconcile
    from s3geo_public.storage import StorageService
    url=os.getenv('S3GEO_TEST_DATABASE_URL')
    if not url:pytest.skip('isolated PostgreSQL required')
    s=Store(url);s.migrate();owner=str(uuid4());p=s.create_resource(owner,'project',{'name':'one'})
    job=s.submit(owner,dict(project_id=str(p['id']),dataset_ids=[],query='test',idempotency_key='crash'))
    s.claim();reservation=s.reserve(owner,100)
    metadata={'storage_key':'known-key','size_bytes':4}
    with s.connection() as c:
        c.execute('UPDATE jobs SET reservation_id=%s WHERE id=%s',(reservation,job['id']))
        c.execute("UPDATE reservations SET object_metadata=%s,created_at=now()-interval '2 hours' WHERE id=%s",(Jsonb([metadata]),reservation))
    s.finish(job['id'],error='worker_error')
    workspace=tmp_path/'tenants'/owner/'jobs'/str(job['id']);workspace.mkdir(parents=True);(workspace/'input').write_text('private')
    monkeypatch.setattr(StorageService,'delete',lambda *args:None)
    settings=SimpleNamespace(runtime_dir=str(tmp_path))
    reconcile(s,tmp_path,True,settings)
    assert not workspace.exists()
    kept=s.reserve(owner,100)
    s.create_resource(owner,'dataset',{'name':'tiny','reservation_id':str(kept)},p['id'])
    with s.connection() as c:c.execute("UPDATE reservations SET object_metadata=%s,created_at=now()-interval '2 hours' WHERE id=%s",(Jsonb([metadata]),kept))
    reconcile(s,tmp_path,True,settings)
    with s.connection() as c:
        row=c.execute('SELECT state,bytes FROM reservations WHERE id=%s',(kept,)).fetchone()
        assert row=={'state':'committed','bytes':4}

def test_reconcile_stale_staging_keeps_linked_data_and_frees_orphans(tmp_path):
    from s3geo_public.maintenance import reconcile
    url=os.getenv('S3GEO_TEST_DATABASE_URL')
    if not url:pytest.skip('isolated PostgreSQL required')
    s=Store(url);s.migrate();owner=str(uuid4());p=s.create_resource(owner,'project',{'name':'one'})
    tenant=tmp_path/'tenants'/owner;(tenant/'datasets').mkdir(parents=True)
    orphan=tenant/'datasets'/'orphan.geojson';orphan.write_text('partial')
    kept=tenant/'datasets'/'kept.geojson';kept.write_text('complete')
    a=s.reserve(owner,100,storage_key='datasets/orphan.geojson')
    b=s.reserve(owner,100,storage_key='datasets/kept.geojson')
    s.create_resource(owner,'dataset',{'storage_key':'datasets/kept.geojson','reservation_id':str(b)},p['id'])
    with s.connection() as c:c.execute("UPDATE reservations SET created_at=now()-interval '2 hours' WHERE owner_id=%s",(owner,))
    reconcile(s,tmp_path)
    assert orphan.exists()
    reconcile(s,tmp_path,True)
    assert not orphan.exists() and kept.exists()
    with s.connection() as c:
        assert c.execute('SELECT state FROM reservations WHERE id=%s',(a,)).fetchone()['state']=='released'
        assert c.execute('SELECT state FROM reservations WHERE id=%s',(b,)).fetchone()['state']=='committed'

def test_purge_honors_retention_policy(tmp_path):
    from psycopg.types.json import Jsonb
    from s3geo_public.maintenance import purge
    url=os.getenv('S3GEO_TEST_DATABASE_URL')
    if not url:pytest.skip('isolated PostgreSQL required')
    s=Store(url);s.migrate();owner=str(uuid4());p=s.create_resource(owner,'project',{'name':'one'})
    d=s.create_resource(owner,'dataset',{'storage_key':'datasets/keep.geojson'},p['id'])
    with s.connection() as c:
        c.execute("UPDATE resources SET deleted_at=now()-interval '31 days' WHERE id=%s",(d['id'],))
        c.execute("INSERT INTO admin_settings(section,revision,value,actor_id,reason) VALUES ('storage',1,%s,%s,'test')",(Jsonb({'retention_days':60}),owner))
    assert purge(s,tmp_path)==[]
    with s.connection() as c:c.execute("UPDATE admin_settings SET value=%s WHERE section='storage'",(Jsonb({'retention_days':10}),))
    assert purge(s,tmp_path)==[{'resource_id':str(d['id']),'action':'purge_dataset'}]

def test_failed_ambiguous_remote_write_retains_manifest_and_quota(tmp_path):
    from psycopg.types.json import Jsonb
    from s3geo_public.maintenance import purge,reconcile
    url=os.getenv('S3GEO_TEST_DATABASE_URL')
    if not url:pytest.skip('isolated PostgreSQL required')
    s=Store(url);s.migrate();owner=str(uuid4());p=s.create_resource(owner,'project',{'name':'one'})
    job=s.submit(owner,dict(project_id=str(p['id']),dataset_ids=[],query='test',idempotency_key='partial'))
    s.claim();reservation=s.reserve(owner,100,storage_key=None)
    manifest={'_storage_incomplete':True,'artifacts':[{'name':'result.json','storage_key':'remote-object'}]}
    with s.connection() as c:
        c.execute('UPDATE jobs SET result=%s,reservation_id=%s WHERE id=%s',(Jsonb(manifest),reservation,job['id']))
        c.execute("UPDATE reservations SET created_at=now()-interval '2 hours' WHERE id=%s",(reservation,))
    s.finish(job['id'],error='worker_error')
    assert s.job(owner,job['id'])['result']==manifest
    s.delete_job(owner,job['id'])
    with s.connection() as c:c.execute("UPDATE jobs SET deleted_at=now()-interval '31 days' WHERE id=%s",(job['id'],))
    from s3geo_public.settings import Settings
    settings=Settings(issuer='https://auth.s3geo.com/realm',audience='https://mcp.s3geo.com/mcp',runtime_dir=str(tmp_path))
    reconcile(s,tmp_path,True);purge(s,tmp_path,True,settings=settings)
    with s.connection() as c:
        assert c.execute('SELECT state FROM reservations WHERE id=%s',(reservation,)).fetchone()['state']=='pending'
        assert c.execute('SELECT result FROM jobs WHERE id=%s',(job['id'],)).fetchone()['result']==manifest

def test_journal_recovery_deletes_exact_object_before_releasing(tmp_path,monkeypatch):
    from types import SimpleNamespace
    from psycopg.types.json import Jsonb
    from s3geo_public.maintenance import reconcile
    from s3geo_public.storage import StorageService
    url=os.getenv('S3GEO_TEST_DATABASE_URL')
    if not url:pytest.skip('isolated PostgreSQL required')
    s=Store(url);s.migrate();owner=str(uuid4())
    s.create_resource(owner,'project',{'name':'one'})
    reservation=s.reserve(owner,100)
    metadata={'storage_profile':'s3-one','storage_key':'tenants/'+owner+'/datasets/exact','size_bytes':4}
    with s.connection() as c:c.execute("UPDATE reservations SET object_metadata=%s,created_at=now()-interval '2 hours' WHERE id=%s",(Jsonb([metadata]),reservation))
    calls=[]
    def fail(self,who,info):calls.append((who,info));raise OSError('unavailable')
    monkeypatch.setattr(StorageService,'delete',fail)
    settings=SimpleNamespace(runtime_dir=str(tmp_path))
    with pytest.raises(OSError):reconcile(s,tmp_path,True,settings)
    with s.connection() as c:assert c.execute('SELECT state FROM reservations WHERE id=%s',(reservation,)).fetchone()['state']=='pending'
    monkeypatch.setattr(StorageService,'delete',lambda self,who,info:calls.append((who,info)))
    reconcile(s,tmp_path,True,settings)
    assert calls[-1]==( __import__('uuid').UUID(owner),metadata)
    with s.connection() as c:assert c.execute('SELECT state FROM reservations WHERE id=%s',(reservation,)).fetchone()['state']=='released'
