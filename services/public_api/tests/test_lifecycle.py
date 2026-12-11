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
