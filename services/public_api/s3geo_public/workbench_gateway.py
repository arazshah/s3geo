"""Authenticated projection of the upstream UI contract onto S3Geo resources.

No raw core API is exposed. All identifiers resolve through the authenticated
owner; computations use the existing bounded queue and allowlisted executor.
"""
import hashlib
import json
import re
import tempfile
import time
from pathlib import Path
from uuid import UUID

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Request, UploadFile
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, ConfigDict, Field

from s3geo_public.resources import ProjectInput, require_scope
from s3geo_public.storage import StorageService
from s3geo_public.store import NotFound


class QueryInput(BaseModel):
    model_config = ConfigDict(extra='forbid')
    query: str = Field(min_length=1, max_length=10000)
    request_id: str = Field(min_length=1, max_length=100)
    inputs: dict[str, str]
    metadata: dict = Field(default_factory=dict)
    user_context: dict = Field(default_factory=dict)
    band_map: dict = Field(default_factory=dict)
    project_id: UUID | None = None


def preview_sample(job,root):
    from s3geo_public.dataset_formats import vector_data
    suffix=job['body']['suffix']
    value=vector_data(Path(root)/('input'+suffix),suffix)
    return {**value,'features':value['features'][:100]}


def wait_for_job(store, owner, id, seconds):
    end = time.monotonic() + seconds
    while True:
        job = store.job(owner, id)
        if job['status'] not in ('queued', 'running'):
            return job
        if time.monotonic() >= end:
            raise HTTPException(504, 'Analysis is still running. Open History to check its status.')
        time.sleep(.2)


def routes(settings, store, principal):
    router = APIRouter(prefix='/api/spatial')
    storage = StorageService(settings)

    def owner(user):
        return str(user.user_id)

    def upload_view(row):
        data = row['data']
        return {'upload_id': str(row['id']), 'project_id': str(row['project_id']),
                'filename': data.get('name', 'dataset'), 'display_name': data.get('display_name', data.get('name', 'dataset')),
                'kind': data.get('kind', 'vector'), 'size_bytes': data.get('size_bytes', 0),
                'created_at': row['created_at'], 'metadata': {k: data[k] for k in ('format','crs','feature_count','sha256') if k in data}}

    def project_view(row, user):
        uploads = store.list_resources(owner(user), 'dataset', row['id'])
        with store.connection() as c:
            jobs = c.execute('SELECT id FROM jobs WHERE owner_id=%s AND project_id=%s AND deleted_at IS NULL ORDER BY created_at DESC LIMIT 100', (owner(user),row['id'])).fetchall()
        return {'schema_version':'1.0.0', 'project_id':str(row['id']), **row['data'],
                'created_at':row['created_at'], 'updated_at':row['updated_at'],
                'uploads':[str(r['id']) for r in uploads], 'requests':[str(j['id']) for j in jobs], 'outputs':[], 'feedback':[]}

    def job_row(id, user):
        try: return store.job(owner(user), UUID(str(id)))
        except ValueError: raise NotFound() from None

    def artifacts(job):
        return (job.get('result') or {}).get('artifacts', [])

    def result_view(job, user):
        result = job.get('result') or {}
        detail = {}
        artifact = next((a for a in artifacts(job) if a.get('name')=='result.json'), None)
        if artifact and artifact.get('size_bytes', 0) <= 16*1024*1024:
            with tempfile.TemporaryDirectory(prefix='s3geo-result-') as tmp:
                path = storage.materialize(owner(user), artifact, Path(tmp)/'result.json')
                detail = json.loads(path.read_text())
        # Only approved presentation fields; internal policy/config never leaves.
        view = {k:detail[k] for k in ('geojson','operations','measurement_crs','warnings') if k in detail}
        return {**view, 'request_id':str(job['id']), 'status':job['status'],
                'answer':result.get('summary', 'Analysis failed.' if job['status']=='failed' else 'Analysis '+job['status']),
                'query':job['body']['query']}

    @router.get('/')
    @router.get('/health')
    def health(user=Depends(principal)):
        return {'status':'ok','service':'S3Geo','contract_version':'1.0.0','core_version':settings.core_version}

    @router.get('/projects')
    def projects(user=Depends(principal)):
        require_scope(user,'projects:read')
        return [project_view(r,user) for r in store.list_resources(owner(user),'project')]

    @router.post('/projects')
    def create(body:ProjectInput,user=Depends(principal)):
        require_scope(user,'analysis:run')
        return project_view(store.create_resource(owner(user),'project',body.model_dump()),user)

    @router.get('/projects/{id}')
    def project(id:UUID,user=Depends(principal)):
        require_scope(user,'projects:read')
        return project_view(store.resource(owner(user),id,'project'),user)

    @router.get('/projects/{id}/data-sources')
    def sources(id:UUID,user=Depends(principal)):
        require_scope(user,'datasets:read');store.resource(owner(user),id,'project')
        return [upload_view(r) for r in store.list_resources(owner(user),'dataset',id)]

    @router.get('/uploads')
    def uploads(user=Depends(principal)):
        require_scope(user,'datasets:read')
        return [upload_view(r) for r in store.list_resources(owner(user),'dataset')]

    @router.post('/uploads/vector')
    def upload_vector(project_id:UUID=Form(...),file:UploadFile=File(...),user=Depends(principal)):
        return ingest(project_id,file,user,False)

    @router.post('/uploads/raster')
    def upload_raster(project_id:UUID=Form(...),file:UploadFile=File(...),user=Depends(principal)):
        return ingest(project_id,file,user,True)

    def ingest(project_id,file,user,raster):
        from s3geo_public.dataset_operations import upload_dataset
        row=upload_dataset(settings,store,project_id,file,user,raster)
        return upload_view(row)

    @router.get('/uploads/{id}')
    @router.get('/data-sources/{id}')
    def dataset(id:UUID,user=Depends(principal)):
        require_scope(user,'datasets:read');return upload_view(store.resource(owner(user),id,'dataset'))

    @router.get('/uploads/{id}/file')
    def dataset_file(id:UUID,user=Depends(principal)):
        require_scope(user,'datasets:read');row=store.resource(owner(user),id,'dataset')
        return StreamingResponse(storage.open_download(owner(user),row['data']),media_type='application/octet-stream',headers={'Content-Disposition':'attachment; filename="dataset.bin"','X-Content-Type-Options':'nosniff'})

    @router.get('/data-sources/{id}/preview')
    def preview(id:UUID,user=Depends(principal)):
        require_scope(user,'datasets:read');row=store.resource(owner(user),id,'dataset');data=row['data']
        from s3geo_public.plan_preview import preview_slots
        from s3geo_public.worker import run_isolated
        view=upload_view(row)
        if data.get('format')=='geotiff':return {**view,'preview':{'kind':'raster','metadata':view['metadata']}}
        with preview_slots(store,owner(user)), tempfile.TemporaryDirectory(prefix='s3geo-preview-') as tmp:
            suffix=Path(data.get('name','input.geojson')).suffix.lower()
            storage.materialize(owner(user),data,Path(tmp)/('input'+suffix))
            value,error=run_isolated({'body':{'suffix':suffix}},tmp,timeout=20,executor=preview_sample)
            if error:raise HTTPException(422,'Preview exceeds the supported resource limits.')
            return {**view,'preview':{'kind':'vector','sample_geojson':value}}

    @router.delete('/data-sources/{id}')
    def delete(id:UUID,user=Depends(principal)):
        require_scope(user,'analysis:run');store.resource(owner(user),id,'dataset');store.delete_resource(owner(user),id)
        return {'deleted':True,'upload_id':str(id)}

    @router.post('/query')
    async def query(body:QueryInput,request:Request,user=Depends(principal)):
        require_scope(user,'analysis:run');require_scope(user,'results:read')
        from starlette.concurrency import run_in_threadpool
        def submit_and_wait():
            try:
                pid=UUID(str(body.project_id or body.metadata.get('project_id')))
                if not body.inputs or set(body.inputs)-{'vector_ref','raster_ref'}:raise ValueError()
                ids=[str(UUID(value)) for value in body.inputs.values()]
            except (ValueError,TypeError):raise HTTPException(422,'Select project datasets; inline data and paths are not accepted.') from None
            store.resource(owner(user),pid,'project')
            for id in ids:
                row=store.resource(owner(user),id,'dataset')
                if str(row['project_id'])!=str(pid):raise NotFound()
            key='workbench-'+hashlib.sha256(body.request_id.encode()).hexdigest()
            with store.connection() as c:
                existing=c.execute('SELECT * FROM jobs WHERE owner_id=%s AND idempotency_key=%s',(owner(user),key)).fetchone()
            if existing:
                previous=existing['body']
                if previous.get('query')!=body.query or previous.get('project_id')!=str(pid) or previous.get('dataset_ids')!=ids:
                    raise HTTPException(409,'This request identifier already belongs to another analysis.')
                return wait_for_job(store,owner(user),existing['id'],min(25,settings.workbench_wait_seconds))
            from s3geo_public.admin_settings import effective_section
            from s3geo_public.planning import provider_settings
            policy={section:effective_section(store,section) for section in ('execution','capabilities')}
            provider,_=provider_settings(settings,policy)
            q=body.query.lower();distance=None
            if policy['execution']['llm_enabled'] and provider.llm_api_key:
                from s3geo_public.model_usage import ModelUsage
                ModelUsage(store,owner(user)).ensure_available()
                operation='planned'
            elif 'buffer' in q:
                operation='buffer';match=re.search(r'\b(\d+(?:\.\d+)?)\s*(m|meters|metres)\b',q)
                if not match:raise HTTPException(422,'Specify a buffer distance in meters.')
                distance=float(match[1])
                if not 0<distance<=100000:raise HTTPException(422,'Buffer distance exceeds the allowed range.')
            elif 'centroid' in q:operation='centroid'
            elif 'valid' in q:operation='validate_geometry'
            elif 'area' in q or 'perimeter' in q:operation='area_perimeter'
            else:raise HTTPException(503,'Natural-language planning requires an enabled central model provider.')
            if operation!='planned' and len(ids)!=1:raise HTTPException(422,'Select one dataset for this operation.')
            from s3geo_public.resources import compatible_datasets
            compatible_datasets({'operation':operation},[store.resource(owner(user),id,'dataset') for id in ids])
            job=store.submit(owner(user),{'project_id':str(pid),'dataset_ids':ids,'query':body.query,'operation':operation,
                'distance_m':distance,'idempotency_key':key})
            return wait_for_job(store,owner(user),job['id'],min(25,settings.workbench_wait_seconds))
        job=await run_in_threadpool(submit_and_wait)
        refreshed=await principal(request)
        if refreshed.user_id!=user.user_id:raise HTTPException(401,'Sign in again.')
        return await run_in_threadpool(result_view,job,user)

    @router.get('/requests')
    def history(user=Depends(principal)):
        require_scope(user,'results:read')
        with store.connection() as c:
            rows=c.execute('SELECT * FROM jobs WHERE owner_id=%s AND deleted_at IS NULL ORDER BY created_at DESC LIMIT 100',(owner(user),)).fetchall()
        return [{'request_id':str(j['id']),'query':j['body']['query'],'status':j['status'],'answer':(j.get('result') or {}).get('summary','')} for j in rows]

    @router.get('/history')
    def scoped_history(project_id:UUID, cursor:int=Query(default=0,ge=0), user=Depends(principal)):
        require_scope(user,'results:read')
        store.resource(owner(user),project_id,'project')
        with store.connection() as c:
            rows=c.execute('SELECT id,body,status,created_at FROM jobs WHERE owner_id=%s AND project_id=%s AND deleted_at IS NULL ORDER BY created_at DESC,id DESC LIMIT 51 OFFSET %s',(owner(user),project_id,cursor)).fetchall()
        items=[{'request_id':str(row['id']),'query':row['body']['query'],'status':row['status'],'created_at':row['created_at']} for row in rows[:50]]
        return {'items':items,'next_cursor':str(cursor+50) if len(rows)>50 else None}

    @router.get('/requests/{id}')
    def record(id:UUID,user=Depends(principal)):
        require_scope(user,'results:read');j=job_row(id,user)
        return {'request_id':str(j['id']),'query':j['body']['query'],'status':j['status'],'production_response':result_view(j,user)}

    @router.get('/requests/{id}/map-layers')
    def layers(id:UUID,user=Depends(principal)):
        require_scope(user,'results:read');view=result_view(job_row(id,user),user)
        return {'request_id':str(id),'layers':[{'id':'result','name':'Analysis result','geojson':view['geojson']}] if view.get('geojson') else []}

    @router.get('/requests/{id}/outputs')
    @router.get('/requests/{id}/outputs/files')
    def outputs(id:UUID,user=Depends(principal)):
        require_scope(user,'results:read');j=job_row(id,user)
        return {'schema_version':'1.0.0','request_id':str(id),'files':[{'filename':a['name'],'size_bytes':a.get('size_bytes',0),'kind':Path(a['name']).suffix.lstrip('.'),'download_url':f"/requests/{id}/outputs/files/{a['name']}"} for a in artifacts(j)]}

    @router.get('/requests/{id}/outputs/files/{filename}')
    @router.get('/requests/{id}/documents/{filename}')
    def output_file(id:UUID,filename:str,user=Depends(principal)):
        require_scope(user,'results:read');j=job_row(id,user)
        if Path(filename).name!=filename or '\\' in filename:raise NotFound()
        a=next((a for a in artifacts(j) if a.get('name')==filename),None)
        if not a or j['status']!='succeeded':raise NotFound()
        return StreamingResponse(storage.open_download(owner(user),a),media_type='application/octet-stream',headers={'Content-Disposition':'attachment; filename="'+filename+'"','X-Content-Type-Options':'nosniff'})

    @router.get('/plugins')
    def plugins(user=Depends(principal)):
        require_scope(user,'projects:read')
        from s3geo_public.planning import capability_inventory
        from s3geo_public.admin_settings import effective_section
        policy=effective_section(store,'capabilities')
        execution=effective_section(store,'execution')
        from s3geo_public.planning import provider_settings
        provider,_=provider_settings(settings,{'execution':execution})
        planned='planned' in policy['enabled'] and execution['llm_enabled'] and bool(provider.llm_api_key) and execution['model_requests_per_day']>0
        implementations={'calculate_area_perimeter':'area_perimeter','buffer_vector_features':'buffer',
                         'extract_centroids':'centroid','validate_geometries':'validate_geometry'}
        rows=[]
        for c in capability_inventory():
            enabled=(planned or implementations.get(c['name']) in policy['enabled']) and c['name'] not in policy['disabled_capabilities']
            rows.append({'plugin_id':c['name'],'enabled':enabled,'capability_count':1,
                'capabilities':[{'name':c['name'],'required_inputs':c['inputs'],'output_kind':c['outputs']}],
                'config_exists':False,'skipped':not enabled,
                'skipped_error':None if enabled else 'Unavailable under the current workspace execution policy.'})
        return rows

    @router.get('/settings/runtime')
    def runtime(user=Depends(principal)):
        from s3geo_public.admin_settings import effective_section
        from s3geo_public.planning import provider_settings
        execution=effective_section(store,'execution')
        provider,_=provider_settings(settings,{'execution':execution})
        return {'llm':{'configured':bool(provider.llm_api_key),'enabled':execution['llm_enabled'],'daily_request_limit':execution['model_requests_per_day'],'quota_unit':'requests_per_user_utc_day'},'plugins':{'policy':'server-managed'},'runtime':{'core_version':settings.core_version,'contract_version':'1.0.0'}}

    def denied(user=Depends(principal)):
        raise HTTPException(403,'This operation is managed by the host and is unavailable in personal workspaces.')

    for method,path in [('GET','/plugins/{plugin_id}'),('PATCH','/plugins/{plugin_id}'),('GET','/plugins/{plugin_id}/config'),('PUT','/plugins/{plugin_id}/config'),('GET','/weights'),('POST','/weights/save'),('POST','/weights/reload'),('POST','/weights/proposals/apply'),('POST','/settings/llm/smoke-test'),('GET','/connectors'),('POST','/connectors/preview'),('POST','/data-sources/connect'),('POST','/data-sources/url'),('POST','/data-sources/postgis'),('POST','/data-sources/wfs'),('POST','/data-sources/wms'),('POST','/data-sources/csv-table'),('PATCH','/data-sources/{id}'),('POST','/planner/intent'),('POST','/feedback'),('POST','/requests/{id}/outputs/save')]:
        router.add_api_route(path,denied,methods=[method])
    return router
