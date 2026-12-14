"""Real spawned workers exercise pinned core with a deterministic test-only provider."""
import hashlib
import json
import os
from pathlib import Path
from uuid import uuid4
import pytest
from s3geo_public.admin_settings import validate_section
from s3geo_public.settings import Settings
from s3geo_public.storage import StorageService
from s3geo_public.store import Store
from s3geo_public.worker import run_isolated,write_artifacts


def static_planned_executor(job,root):
    """Importable spawn target; production sources and external providers stay untouched."""
    from orchestrator.planning import llm_spec_generator as llm
    from s3geo_public.core_adapter import execute
    from s3geo_public import llm_client as host
    original=host.HostLLMClient
    def static_client(**kwargs):return llm.StaticLLMClient(json.dumps(job['_test_query_spec']))
    host.HostLLMClient=static_client
    try:return execute(job,root)
    finally:host.HostLLMClient=original


@pytest.fixture
def planned(monkeypatch,tmp_path):
    url=os.getenv('S3GEO_TEST_DATABASE_URL')
    if not url:pytest.skip('Isolated PostgreSQL required')
    for key,value in {'DATABASE_URL':url,'RUNTIME_DIR':str(tmp_path/'runtime'),
                      'ISSUER':'https://auth.example/realm','AUDIENCE':'https://mcp.example/mcp',
                      'STORAGE_BACKEND':'local','STORAGE_PROFILE':'local-v1',
                      'LLM_API_KEY':'test-only-not-a-real-provider-key'}.items():
        monkeypatch.setenv('S3GEO_'+key,value)
    store=Store(url);store.migrate();owner=str(uuid4());project=store.create_resource(owner,'project',{'name':'Planned workflows'})
    settings=Settings();storage=StorageService(settings)
    import s3geo_public.core_adapter as adapter
    import plugins.ndvi_calculator as ndvi
    import orchestrator.planning.dag_executor as dag
    sources=[Path(module.__file__) for module in (adapter,ndvi,dag)]
    before={path:hashlib.sha256(path.read_bytes()).hexdigest() for path in sources}
    yield store,owner,project,storage,tmp_path
    assert {path:hashlib.sha256(path.read_bytes()).hexdigest() for path in sources}==before


def dataset(context,path,format,kind):
    store,owner,project,storage,tmp_path=context
    metadata=storage.persist(owner,path)
    return store.create_resource(owner,'dataset',dict(metadata,name=path.name,format=format,kind=kind),project['id'])


def job(context,datasets,spec):
    store,owner,project,storage,tmp_path=context
    return {'id':str(uuid4()),'owner_id':owner,'_test_query_spec':spec,'body':{
        'project_id':str(project['id']),'dataset_ids':[str(row['id']) for row in datasets],
        'operation':'planned','query':spec['raw_query'],
        '_settings_revisions':{'execution':3,'capabilities':2},
        '_policy':{'execution':validate_section('execution',{'llm_enabled':True}),
                   'capabilities':validate_section('capabilities',{})}}}


def test_spawned_multilayer_transform_and_nearest_map(planned):
    *_,tmp_path=planned
    layers=[]
    for index,longitude in enumerate((51,51.001)):
        path=tmp_path/f'layer-{index}.geojson'
        path.write_text(json.dumps({'type':'FeatureCollection','features':[{
            'type':'Feature','properties':{'name':f'point-{index}'},
            'geometry':{'type':'Point','coordinates':[longitude,35]}}]}))
        layers.append(dataset(planned,path,'geojson','vector'))
    spec={'raw_query':'Find the nearest target for each source in metres','goal':'Nearest target',
          'entities':[{'ref':'layer_1','kind':'vector'},{'ref':'layer_2','kind':'vector'}],
          'operations':[
              {'op':'crs_transform','inputs':{'vector':'layer_1'},'params':{'source_crs':'EPSG:4326','target_crs':'EPSG:32639'},'output':'source_metric'},
              {'op':'crs_transform','inputs':{'vector':'layer_2'},'params':{'source_crs':'EPSG:4326','target_crs':'EPSG:32639'},'output':'target_metric'},
              {'op':'spatial_nearest','inputs':{'source':'source_metric','target':'target_metric'},'params':{'source_crs':'EPSG:32639','target_crs':'EPSG:32639','k':1},'output':'nearest'}],
          'outputs':[{'kind':'vector_layer','source':'nearest','config':{}}]}
    result,error=run_isolated(job(planned,layers,spec),str(tmp_path/'vector-job'),timeout=10,executor=static_planned_executor)
    assert error is None
    assert result['operations']==['crs_transform','crs_transform','spatial_nearest']
    feature=result['geojson']['features'][0]
    assert feature['geometry']['coordinates']==pytest.approx([51,35],abs=1e-5)
    assert 85<feature['properties']['_nearest_distance']<100
    assert result['measurement_crs']=='EPSG:32639'
    assert result['settings_revisions']=={'execution':3,'capabilities':2}
    assert str(tmp_path) not in json.dumps(result)


def test_spawned_raster_ndvi_export_and_durable_storage(planned):
    import numpy as np
    import rasterio
    from rasterio.transform import from_origin
    store,owner,project,storage,tmp_path=planned
    path=tmp_path/'bands.tif'
    with rasterio.open(path,'w',driver='GTiff',width=2,height=2,count=2,dtype='uint8',
                       crs='EPSG:4326',transform=from_origin(50,36,.1,.1)) as target:
        target.write(np.array([[[1,2],[3,6]],[[3,6],[3,2]]],dtype='uint8'))
    raster=dataset(planned,path,'geotiff','raster')
    spec={'raw_query':'Calculate NDVI using RED band 1 and NIR band 2','goal':'Vegetation index',
          'entities':[{'ref':'layer_1','kind':'raster'}],
          'operations':[{'op':'ndvi','inputs':{'raster':'layer_1'},'params':{'red_band':1,'nir_band':2},'output':'vegetation'}],
          'outputs':[{'kind':'raster_layer','source':'vegetation','config':{}}]}
    root=tmp_path/'raster-job'
    result,error=run_isolated(job(planned,[raster],spec),str(root),timeout=10,executor=static_planned_executor)
    assert error is None
    assert result['operations']==['ndvi']
    assert np.asarray(result['output']['data']).reshape(2,2)==pytest.approx(np.array([[.5,.5],[0,-.5]]))
    files=write_artifacts(result,root)
    assert {'output.tif','preview.png','result.json','report.html'}<=set(files)
    with rasterio.open(root/'output.tif') as output:
        assert output.crs.to_epsg()==4326
        assert output.read(1)==pytest.approx(np.array([[.5,.5],[0,-.5]]))
    assert (root/'preview.png').read_bytes().startswith(b'\x89PNG')
    artifact=storage.persist(owner,root/'output.tif',category='jobs')
    assert b''.join(storage.open_download(owner,artifact))==(root/'output.tif').read_bytes()
    assert artifact['sha256']==hashlib.sha256((root/'output.tif').read_bytes()).hexdigest()
