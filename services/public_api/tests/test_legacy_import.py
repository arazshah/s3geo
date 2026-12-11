import json,os
from uuid import uuid4
import pytest
from s3geo_public.legacy import import_manifest
from s3geo_public.store import Store

def test_legacy_import_requires_explicit_owner_is_dry_by_default_and_idempotent(tmp_path):
    url=os.getenv('S3GEO_TEST_DATABASE_URL')
    if not url:pytest.skip('isolated PostgreSQL required')
    store=Store(url);store.migrate();owner=str(uuid4())
    old=tmp_path/'old';old.mkdir();new=tmp_path/'new'
    (old/'data.geojson').write_text(json.dumps({'type':'FeatureCollection','features':[]}))
    manifest={'projects':[{'legacy_id':'one','owner_id':owner,'name':'one','datasets':[{'relative_path':'data.geojson'}]}]}
    assert import_manifest(store,old,new,manifest)
    assert store.list_resources(owner,'project')==[]
    import_manifest(store,old,new,manifest,apply=True)
    import_manifest(store,old,new,manifest,apply=True)
    assert len(store.list_resources(owner,'project'))==1
    assert len(store.list_resources(owner,'dataset'))==1
    assert (old/'data.geojson').exists()

def test_legacy_manifest_cannot_escape_source_root(tmp_path):
    (tmp_path/'old').mkdir();(tmp_path/'outside.json').write_text('{}')
    with pytest.raises(ValueError):
        import_manifest(None,tmp_path/'old',tmp_path/'new',{'projects':[{'legacy_id':'one','owner_id':str(uuid4()),'name':'one','datasets':[{'relative_path':'../outside.json'}]}]})
