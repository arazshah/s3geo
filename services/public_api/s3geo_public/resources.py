import json
from pathlib import Path
from uuid import UUID,uuid4
from typing import Literal
from fastapi import APIRouter,Depends,HTTPException,Request,UploadFile,File,Form,Query
from fastapi.responses import FileResponse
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
    operation:Literal['auto','area_perimeter','buffer','centroid','validate_geometry']='auto'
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

    @router.post('/uploads/vector',status_code=201)
    def upload(project_id:UUID=Form(...),file:UploadFile=File(...),user=Depends(principal)):
        require_scope(user,'analysis:run');store.resource(owner(user),project_id,'project')
        if Path(file.filename or '').suffix.lower() not in ('.json','.geojson'):
            raise HTTPException(415,'در این نسخه فایل GeoJSON پذیرفته می‌شود')
        root=tenant_root(settings,user.user_id)/'datasets';root.mkdir(exist_ok=True)
        path=root/(str(uuid4())+'.geojson');size=0
        reservation=store.reserve(owner(user),100*1024*1024,storage_key=str(path.relative_to(tenant_root(settings,user.user_id))))
        try:
            with path.open('xb') as target:
                while chunk:=file.file.read(1024*1024):
                    size+=len(chunk)
                    if size>100*1024*1024:raise HTTPException(413,'فایل بیش از حد بزرگ است')
                    target.write(chunk)
            try:
                data=json.loads(path.read_text(encoding='utf-8'),parse_constant=lambda value:(_ for _ in ()).throw(ValueError()))
            except (ValueError,RecursionError):raise HTTPException(422,'JSON معتبر نیست')
            if not isinstance(data,dict) or data.get('type')!='FeatureCollection' or not isinstance(data.get('features'),list):
                raise HTTPException(422,'GeoJSON FeatureCollection لازم است')
            from shapely.geometry import shape
            for feature in data['features']:
                if not isinstance(feature,dict) or feature.get('type')!='Feature' or not isinstance(feature.get('properties') or {},dict):
                    raise HTTPException(422,'ساختار عارضه معتبر نیست')
                try:
                    geometry=shape(feature['geometry'])
                    import math
                    if geometry.is_empty or not all(math.isfinite(n) for n in geometry.bounds):raise ValueError()
                    minx,miny,maxx,maxy=geometry.bounds
                    if minx < -180 or maxx > 180 or miny < -90 or maxy > 90:raise ValueError()
                except Exception:raise HTTPException(422,'هندسه باید مختصات معتبر WGS84 داشته باشد') from None
            # Schema only; never persist caller-supplied server paths or remote references.
            fields=sorted({str(k) for f in data['features'][:100] if isinstance(f,dict) for k in (f.get('properties') or {})})
            info={'name':Path(file.filename or 'dataset').name,'storage_key':str(path.relative_to(tenant_root(settings,user.user_id))),
                'size_bytes':size,'feature_count':len(data['features']),'fields':fields,'crs':'EPSG:4326','reservation_id':str(reservation)}
            resource=store.create_resource(owner(user),'dataset',info,str(project_id))
            with store.connection() as c:c.execute("UPDATE reservations SET bytes=%s,state='committed' WHERE id=%s",(size,reservation))
            return public_dataset(resource)
        except Exception:
            path.unlink(missing_ok=True);store.reservation_state(reservation,'released');raise
        finally:file.file.close()

    async def account_principal(request:Request):
        user=await principal(request)
        if request.headers.get('authorization') or not getattr(request.state,'csrf',None):
            raise HTTPException(403,'مدیریت حساب فقط با ورود وب مجاز است')
        return user

    @router.get('/account/tokens')
    def tokens(user=Depends(account_principal)):return store.tokens(owner(user))
    @router.post('/account/tokens',status_code=201)
    def create_token(body:TokenInput,user=Depends(account_principal)):
        if not set(body.scopes)<=user.scopes or not set(body.scopes)<=ALL_SCOPES:raise HTTPException(403,'دسترسی نامعتبر است')
        key,info=store.issue_token(owner(user),body.name,body.scopes,body.days,settings.token_pepper)
        return dict(info,token=key)
    @router.delete('/account/tokens/{id}')
    def revoke_token(id:UUID,user=Depends(account_principal)):
        store.revoke_token(owner(user),id);return {'ok':True}
    @router.get('/account/usage')
    def usage(user=Depends(account_principal)):
        with store.connection() as c:
            row=c.execute("SELECT coalesce(sum(bytes),0) AS bytes FROM reservations WHERE owner_id=%s AND state IN ('pending','committed')",(owner(user),)).fetchone()
            return dict(row,limit_bytes=1073741824)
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
        if len(body.dataset_ids)!=1:raise HTTPException(422,'یک لایهٔ GeoJSON انتخاب کنید')
        job=store.submit(owner(user),body.model_dump(mode='json'));return job_public(job)
    @router.delete('/analysis-jobs/{id}')
    def delete_job(id:UUID,user=Depends(principal)):
        require_scope(user,'analysis:run');store.delete_job(owner(user),id);return {'ok':True}
    @router.get('/analysis-jobs/{id}')
    def status(id:UUID,user=Depends(principal)):
        require_scope(user,'results:read');return job_public(store.job(owner(user),id))
    @router.get('/analysis-jobs/{id}/results')
    def results(id:UUID,user=Depends(principal)):
        require_scope(user,'results:read');job=store.job(owner(user),id)
        if job['status']!='succeeded':raise HTTPException(409,'نتیجه هنوز آماده نیست')
        return job['result']
    @router.get('/analysis-jobs/{id}/files/{filename}')
    def download(id:UUID,filename:str,user=Depends(principal)):
        require_scope(user,'results:read');job=store.job(owner(user),id)
        if job['status']!='succeeded' or filename!='result.json':raise NotFound()
        root=tenant_root(settings,user.user_id)/'jobs'/str(id)
        path=root/'result.json'
        if not path.is_file() or path.is_symlink() or not path.resolve().is_relative_to(root.resolve()):raise NotFound()
        return FileResponse(path,media_type='application/json',filename='result.json',headers={'Cache-Control':'no-store','X-Content-Type-Options':'nosniff'})
    return router

def public_dataset(row):
    row=dict(row);row['data']={k:v for k,v in row['data'].items() if k not in ('storage_key','reservation_id')};return row

def job_public(job):
    return {k:job[k] for k in ('id','status','created_at','updated_at','error_code')}
