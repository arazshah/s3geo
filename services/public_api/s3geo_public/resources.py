import json
import tempfile
from s3geo_public.storage import StorageService
from s3geo_public.dataset_formats import inspect_dataset, vector_data, raster_preview
from pathlib import Path
from uuid import UUID,uuid4
from typing import Literal
from fastapi import APIRouter,Depends,HTTPException,Request,UploadFile,File,Form,Query
from fastapi.responses import FileResponse, StreamingResponse, Response
from pydantic import BaseModel,Field,ConfigDict
from s3geo_public.store import NotFound,Conflict,QuotaExceeded

ALL_SCOPES=frozenset(['projects:read','datasets:read','analysis:preview','analysis:run','results:read'])
class ProjectInput(BaseModel):
    model_config=ConfigDict(extra='forbid')
    name:str=Field(min_length=1,max_length=200)
    description:str=Field(default='',max_length=2000)
class TokenInput(BaseModel):
    name:str=Field(min_length=1,max_length=100)
    scopes:list[str]
    days:int=Field(default=30,ge=1,le=90)
class Submission(BaseModel):
    model_config=ConfigDict(extra='forbid')
    project_id:UUID
    dataset_ids:list[UUID]=Field(default_factory=list,max_length=20)
    query:str=Field(min_length=1,max_length=10000)
    operation:Literal['auto','planned','area_perimeter','buffer','centroid','validate_geometry']='auto'
    distance_m:float|None=Field(default=None,gt=0,le=100000,allow_inf_nan=False)
    idempotency_key:str=Field(min_length=1,max_length=100)

def require_scope(user,scope):
    if scope not in user.scopes:raise HTTPException(403,detail={'code':'scope_required'})

def tenant_root(settings,owner):
    root=Path(settings.runtime_dir).resolve()/'tenants'/str(UUID(str(owner)))
    root.mkdir(parents=True,exist_ok=True)
    return root

def routes(settings,store,principal):
    router=APIRouter(prefix='/api/v1')
    def owner(user):return str(user.user_id)

    @router.post('/projects',status_code=201)
    def create_project(body:ProjectInput,user=Depends(principal)):
        require_scope(user,'analysis:run')
        return store.create_resource(owner(user),'project',body.model_dump())
    @router.get('/projects')
    def projects(limit:int=Query(50,ge=1,le=100),offset:int=Query(0,ge=0),user=Depends(principal)):
        require_scope(user,'projects:read');return store.list_resources(owner(user),'project',limit=limit,offset=offset)
    @router.get('/projects/{id}')
    def project(id:UUID,user=Depends(principal)):
        require_scope(user,'projects:read');return store.resource(owner(user),id,'project')
    @router.get('/projects/{id}/data-sources')
    def datasets(id:UUID,user=Depends(principal)):
        require_scope(user,'datasets:read');store.resource(owner(user),id,'project')
        return [public_dataset(r) for r in store.list_resources(owner(user),'dataset',id)]
    @router.get('/data-sources/{id}')
    def dataset(id:UUID,user=Depends(principal)):
        require_scope(user,'datasets:read');return public_dataset(store.resource(owner(user),id,'dataset'))
    @router.delete('/resources/{id}')
    def remove(id:UUID,user=Depends(principal)):
        require_scope(user,'analysis:run');store.delete_resource(owner(user),id);return {'ok':True}

    storage=StorageService(settings)

    def upload_dataset(project_id,file,user,raster=False):
        require_scope(user,'analysis:run');store.resource(owner(user),project_id,'project')
        extension=Path(file.filename or '').suffix.lower()
        allowed=('.tif','.tiff') if raster else ('.json','.geojson','.csv','.gpkg','.zip')
        if extension not in allowed:raise HTTPException(415,'Unsupported upload format')
        from s3geo_public.admin_settings import effective_section
        policy=effective_section(store,'storage');maximum=min(policy['max_upload_bytes'],100*1024*1024)
        with store.connection() as c:
            override=c.execute('SELECT quota_bytes FROM users WHERE id=%s',(owner(user),)).fetchone()['quota_bytes']
            quota=min(policy['quota_bytes'],override) if override is not None else policy['quota_bytes']
            used=c.execute("SELECT coalesce(sum(bytes),0) AS bytes FROM reservations WHERE owner_id=%s AND state IN ('pending','committed')",(owner(user),)).fetchone()['bytes']
        budget=min(maximum,max(0,quota-used))
        if not budget:raise QuotaExceeded()
        # reserve() serializes owner allocations and rechecks quota after this estimate.
        reservation=store.reserve(owner(user),budget,limit=quota)
        saved=None;created=False;persist_attempted=False
        try:
            with tempfile.TemporaryDirectory(prefix='s3geo-upload-') as workspace:
                path=Path(workspace)/('input'+extension);size=0
                with path.open('xb') as target:
                    while chunk:=file.file.read(1024*1024):
                        size+=len(chunk)
                        if size>budget:
                            if budget<maximum:raise QuotaExceeded()
                            raise HTTPException(413,'Upload exceeds the file size limit')
                        target.write(chunk)
                info=inspect_dataset(path,extension,raster)
                saved=storage.prepare(owner(user),path,suffix=extension)
                from psycopg.types.json import Jsonb
                with store.connection() as c:c.execute('UPDATE reservations SET object_metadata=%s WHERE id=%s',(Jsonb([saved]),reservation))
                persist_attempted=True
                saved=storage.persist(owner(user),path,prepared=saved)
                info.update(saved);info.update(name=Path(file.filename or 'dataset').name,reservation_id=str(reservation))
                resource=store.create_resource(owner(user),'dataset',info,str(project_id));created=True
                with store.connection() as c:c.execute("UPDATE reservations SET bytes=%s,state='committed' WHERE id=%s",(size,reservation))
                return public_dataset(resource)
        except Exception:
            # Keep quota reserved if durable metadata exists or object deletion fails.
            if not created and (saved is not None or not persist_attempted):
                if saved:storage.delete(owner(user),saved)
                store.reservation_state(reservation,'released')
            raise
        finally:file.file.close()

    @router.post('/uploads/vector',status_code=201)
    def upload(project_id:UUID=Form(...),file:UploadFile=File(...),user=Depends(principal)):
        return upload_dataset(project_id,file,user)

    @router.post('/uploads/raster',status_code=201)
    def upload_raster(project_id:UUID=Form(...),file:UploadFile=File(...),user=Depends(principal)):
        return upload_dataset(project_id,file,user,True)

    @router.get('/data-sources/{id}/download')
    def dataset_download(id:UUID,user=Depends(principal)):
        require_scope(user,'datasets:read');row=store.resource(owner(user),id,'dataset');info=row['data']
        return StreamingResponse(storage.open_download(owner(user),info),media_type='application/octet-stream',headers={'Cache-Control':'no-store','X-Content-Type-Options':'nosniff'})

    @router.get('/data-sources/{id}/content')
    def dataset_content(id:UUID,user=Depends(principal)):
        require_scope(user,'datasets:read');info=store.resource(owner(user),id,'dataset')['data']
        if info.get('format')=='geotiff':raise HTTPException(415,'Raster preview is unavailable')
        extension=Path(info.get('name','input.geojson')).suffix.lower()
        with tempfile.TemporaryDirectory(prefix='s3geo-preview-') as workspace:
            path=storage.materialize(owner(user),info,Path(workspace)/('input'+extension))
            return vector_data(path,extension)

    @router.get('/data-sources/{id}/preview.png')
    def dataset_preview(id:UUID,user=Depends(principal)):
        require_scope(user,'datasets:read');info=store.resource(owner(user),id,'dataset')['data']
        if info.get('format')!='geotiff':raise HTTPException(415,'PNG preview requires a GeoTIFF dataset')
        with tempfile.TemporaryDirectory(prefix='s3geo-raster-preview-') as workspace:
            path=storage.materialize(owner(user),info,Path(workspace)/'input.tif')
            return Response(raster_preview(path),media_type='image/png',headers={'Cache-Control':'private, no-store','X-Content-Type-Options':'nosniff'})

    async def account_principal(request:Request):
        user=await principal(request)
        if request.headers.get('authorization') or not getattr(request.state,'csrf',None):
            raise HTTPException(403,'Account management requires a browser session')
        return user

    @router.get('/account/tokens')
    def tokens(user=Depends(account_principal)):return store.tokens(owner(user))
    @router.post('/account/tokens',status_code=201)
    def create_token(body:TokenInput,user=Depends(account_principal)):
        if not set(body.scopes)<=user.scopes or not set(body.scopes)<=ALL_SCOPES:raise HTTPException(403,'Invalid scopes')
        key,info=store.issue_token(owner(user),body.name,body.scopes,body.days,settings.token_pepper)
        return dict(info,token=key)
    @router.delete('/account/tokens/{id}')
    def revoke_token(id:UUID,user=Depends(account_principal)):
        store.revoke_token(owner(user),id);return {'ok':True}
    @router.get('/account/usage')
    def usage(user=Depends(account_principal)):
        from s3geo_public.admin_settings import effective_section
        maximum=effective_section(store,'storage')['quota_bytes']
        with store.connection() as c:
            row=c.execute("SELECT coalesce(sum(bytes),0) AS bytes FROM reservations WHERE owner_id=%s AND state IN ('pending','committed')",(owner(user),)).fetchone()
            override=c.execute('SELECT quota_bytes FROM users WHERE id=%s',(owner(user),)).fetchone()
            return dict(row,limit_bytes=min(maximum,override['quota_bytes']) if override and override['quota_bytes'] is not None else maximum)
    @router.get('/account/connections')
    def connections(user=Depends(account_principal)):
        return {'manage_url':settings.issuer+'/account/','access_token_max_age_seconds':300}
    @router.get('/account/activity')
    def activity(user=Depends(account_principal)):
        with store.connection() as c:return c.execute('SELECT action,resource_id,created_at FROM audit_events WHERE owner_id=%s ORDER BY created_at DESC LIMIT 100',(owner(user),)).fetchall()
    @router.get('/account/sessions')
    def sessions(user=Depends(account_principal)):
        with store.connection() as c:return c.execute('SELECT digest AS id,created_at,expires_at FROM web_sessions WHERE owner_id=%s AND expires_at>now()',(owner(user),)).fetchall()
    @router.delete('/account/sessions/{id}')
    def revoke_session(id:str,user=Depends(account_principal)):
        with store.connection() as c:
            if not c.execute('DELETE FROM web_sessions WHERE digest=%s AND owner_id=%s RETURNING digest',(id,owner(user))).fetchone():raise NotFound()
        return {'ok':True}
    @router.post('/analysis-jobs',status_code=202)
    @router.post('/query',status_code=202)
    def submit(body:Submission,user=Depends(principal)):
        require_scope(user,'analysis:run')
        if not body.dataset_ids or (body.operation!='planned' and len(body.dataset_ids)!=1):raise HTTPException(422,'Select the required input datasets')
        compatible_datasets(body,[store.resource(owner(user),id,'dataset') for id in body.dataset_ids])
        job=store.submit(owner(user),body.model_dump(mode='json'));return job_public(job)
    @router.delete('/analysis-jobs/{id}')
    def delete_job(id:UUID,user=Depends(principal)):
        require_scope(user,'analysis:run');store.delete_job(owner(user),id);return {'ok':True}
    @router.get('/analysis-jobs')
    def history(limit:int=Query(50,ge=1,le=100),offset:int=Query(0,ge=0),user=Depends(principal)):
        require_scope(user,'results:read')
        with store.connection() as c:
            rows=c.execute('SELECT * FROM jobs WHERE owner_id=%s AND deleted_at IS NULL ORDER BY created_at DESC LIMIT %s OFFSET %s',(owner(user),limit,offset)).fetchall()
        return [job_public(row) for row in rows]
    @router.get('/analysis-jobs/{id}')
    def status(id:UUID,user=Depends(principal)):
        require_scope(user,'results:read');return job_public(store.job(owner(user),id))
    @router.get('/analysis-jobs/{id}/results')
    def results(id:UUID,user=Depends(principal)):
        require_scope(user,'results:read');job=store.job(owner(user),id)
        if job['status']!='succeeded':raise HTTPException(409,'Result is not ready')
        return public_result(job['result'])
    @router.get('/analysis-jobs/{id}/files/{filename}')
    def download(id:UUID,filename:str,user=Depends(principal)):
        require_scope(user,'results:read');job=store.job(owner(user),id)
        if job['status']!='succeeded':raise NotFound()
        artifact=next((a for a in (job.get('result') or {}).get('artifacts',[]) if a.get('name')==filename),None)
        if artifact and artifact.get('storage_key'):
            return StreamingResponse(storage.open_download(owner(user),artifact),media_type='application/octet-stream',headers={'Cache-Control':'no-store','X-Content-Type-Options':'nosniff'})
        if filename!='result.json':raise NotFound()
        root=tenant_root(settings,user.user_id)/'jobs'/str(id)
        path=root/'result.json'
        if not path.is_file() or path.is_symlink() or not path.resolve().is_relative_to(root.resolve()):raise NotFound()
        return FileResponse(path,media_type='application/json',filename='result.json',headers={'Cache-Control':'no-store','X-Content-Type-Options':'nosniff'})
    return router

def public_dataset(row):
    row=dict(row);row['data']={k:v for k,v in row['data'].items() if k not in ('storage_key','storage_profile','reservation_id')};return row

def job_public(job):
    return {k:job[k] for k in ('id','status','created_at','updated_at','error_code')}


def public_result(result):
    if isinstance(result,dict):
        return {key:public_result(value) for key,value in result.items() if key not in ('storage_key','storage_profile','reservation_id')}
    if isinstance(result,list):return [public_result(item) for item in result]
    return result


def compatible_datasets(body,rows):
    operation=body.operation if hasattr(body,'operation') else body.get('operation','auto')
    for row in rows:
        info=row['data']
        if info.get('analyzable') is False or (operation!='planned' and info.get('format')=='geotiff'):
            raise HTTPException(422,'Selected dataset is incompatible with this operation')
    return True
