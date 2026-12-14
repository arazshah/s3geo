"""Bounded, owner-scoped upstream planning without capability execution."""
from contextlib import contextmanager
import hashlib
from pathlib import Path
import tempfile
from uuid import uuid4
from s3geo_public.store import Conflict


def preview_layers(query,layers,settings,policy,usage=None):
    from s3geo_public.planning import generate_plan
    from orchestrator.planning.llm_spec_generator import query_spec_to_dict
    spec,plan,reg=generate_plan(query,layers,settings,policy,usage=usage)
    document=query_spec_to_dict(spec)
    return {'supported':True,'can_run':True,'validation_only':False,'summary':spec.goal,
            'operations':[{'name':op['op'],'inputs':op.get('inputs',{}),'params':op.get('params',{}),'output':op['output']} for op in document['operations']],
            'warnings':[], 'required_inputs':[], 'executable_plan':document}


def preview_execute(job,root):
    """Spawn-safe child; environment credentials are never serialized to the child job."""
    from s3geo_public.settings import Settings
    from s3geo_public.store import Store
    from s3geo_public.storage import StorageService
    settings=Settings();store=Store(settings.database_url);storage=StorageService(settings)
    layers={};root=Path(root)
    for index,id in enumerate(job['body']['dataset_ids']):
        row=store.resource(str(job['owner_id']),id,'dataset')
        if str(row['project_id'])!=str(job['body']['project_id']):raise ValueError('Dataset is outside project')
        destination=root/f'input-{index}'
        storage.materialize(str(job['owner_id']),row['data'],destination)
        if row['data'].get('format')=='geotiff':
            import rasterio
            with rasterio.open(destination) as src:
                if src.width*src.height*src.count>2_000_000:raise ValueError('Raster exceeds in-memory analysis limit')
                layers['layer_'+str(index+1)]={'data':src.read().tolist(),'metadata':{
                    'crs':str(src.crs),'transform':list(src.transform)[:6],
                    'width':src.width,'height':src.height,'count':src.count,'nodata':src.nodata}}
        else:
            from s3geo_public.dataset_formats import vector_data
            layers['layer_'+str(index+1)]=vector_data(destination,Path(row['data'].get('name','input.geojson')).suffix.lower())
    from s3geo_public.model_usage import ModelUsage
    usage=ModelUsage(store,str(job['owner_id']),str(job['id']),'preview')
    result=preview_layers(job['body']['query'],layers,settings,job['body']['_policy'],usage=usage)
    # Preserve the validated query-spec structure, including output config; never
    # turn a plan preview into an altered execution specification.
    def redact(value):
        if isinstance(value,dict):return {key:redact(child) for key,child in value.items()}
        if isinstance(value,list):return [redact(child) for child in value]
        if isinstance(value,str):return value.replace(str(root),'[runtime]')
        return value
    return redact(result)


@contextmanager
def preview_slots(store,owner):
    """Session locks bound one request per user and two across API replicas."""
    owner_key=int.from_bytes(hashlib.sha256(('preview:'+str(owner)).encode()).digest()[:8],signed=True)
    with store.connection() as c:
        acquired=c.execute('SELECT pg_try_advisory_lock(%s) AS locked',(owner_key,)).fetchone()['locked']
        if not acquired:raise Conflict('A plan preview is already running for this user')
        slot=None
        try:
            for candidate in (0,1):
                if c.execute('SELECT pg_try_advisory_lock(782345620,%s) AS locked',(candidate,)).fetchone()['locked']:
                    slot=candidate;break
            if slot is None:raise Conflict('Plan preview capacity is busy')
            yield
        finally:
            if slot is not None:c.execute('SELECT pg_advisory_unlock(782345620,%s)',(slot,))
            c.execute('SELECT pg_advisory_unlock(%s)',(owner_key,))


def preview_plan(settings,store,owner,body,policy):
    """Caller authenticates, checks preview scope and ownership before allocating a slot."""
    from s3geo_public.worker import run_isolated
    root=Path(settings.runtime_dir)/'previews';root.mkdir(parents=True,exist_ok=True)
    job={'id':str(uuid4()),'owner_id':str(owner),'body':{
        'project_id':str(body.project_id),'dataset_ids':[str(id) for id in body.dataset_ids],
        'query':body.query,'_policy':policy}}
    with preview_slots(store,owner),tempfile.TemporaryDirectory(prefix='plan-',dir=root) as workspace:
        result,error=run_isolated(job,workspace,timeout=min(60,policy['execution']['timeout_seconds']),executor=preview_execute)
        if error=='model_quota_exceeded':
            from s3geo_public.store import QuotaExceeded
            raise QuotaExceeded('Daily central model request quota exceeded')
        if error:raise ValueError('Plan preview could not be generated')
        return result
