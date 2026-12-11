"""Browser-session-only administrative API. Analysis credentials confer no privilege."""
from uuid import UUID
from typing import Literal
from fastapi import APIRouter,Depends,HTTPException,Request,Query
from pydantic import BaseModel,ConfigDict,Field
from s3geo_public.admin_store import AdminStore
from s3geo_public.store import Conflict

PERMISSIONS={
 'owner':['overview:read','users:read','users:write','settings:read','settings:write','jobs:read','jobs:cancel','audit:read','storage:test'],
 'administrator':['overview:read','users:read','settings:read','settings:write','jobs:read','jobs:cancel','audit:read'],
 'operator':['overview:read','jobs:read','jobs:cancel'], 'member':[]}

def admin_identity(settings,store,request,user):
    if getattr(request.state,'auth_method',None)!='browser_session':raise HTTPException(403,detail={'code':'admin_browser_session_required'})
    role=AdminStore(store).role(str(user.user_id))
    if not PERMISSIONS.get(role):raise HTTPException(403,detail={'code':'admin_role_required'})
    if getattr(settings,'admin_require_mfa',True) and getattr(request.state,'mfa_verified',False) is not True:
        raise HTTPException(403,detail={'code':'admin_mfa_required'})
    return {'role':role,'permissions':PERMISSIONS[role]}
class Change(BaseModel):
    model_config=ConfigDict(extra='forbid')
    reason:str=Field(min_length=3,max_length=500,pattern=r'^[^\x00-\x1f]+$')
class UserChange(Change):
    role:Literal['owner','administrator','operator','member']|None=None
    disabled:bool|None=None
    quota_bytes:int|None=Field(default=None,ge=1048576,le=1099511627776,strict=True)
class SettingsChange(Change):
    expected_revision:int=Field(ge=0)
    value:dict

def routes(settings,store,principal):
    router=APIRouter(prefix='/api/v1/admin');db=AdminStore(store)
    def access(request:Request,user=Depends(principal)):
        identity=admin_identity(settings,store,request,user)
        return user,identity
    def require(ctx,permission):
        user,identity=ctx
        if permission not in identity['permissions']:raise HTTPException(403,detail={'code':'admin_permission_required'})
        return str(user.user_id)
    @router.get('/me')
    def me(ctx=Depends(access)):return ctx[1]
    @router.get('/overview')
    def overview(ctx=Depends(access)):
        require(ctx,'overview:read');return db.overview()
    @router.get('/users')
    def users(limit:int=Query(50,ge=1,le=100),offset:int=Query(0,ge=0),ctx=Depends(access)):
        require(ctx,'users:read');return db.users(limit,offset)
    @router.patch('/users/{id}')
    def update_user(id:UUID,body:UserChange,ctx=Depends(access)):
        actor=require(ctx,'users:write')
        if body.role is None and body.disabled is None and 'quota_bytes' not in body.model_fields_set:raise HTTPException(422,'A role, disabled state or quota is required')
        try:db.change_user(actor,id,body.role,body.disabled,body.reason,**({'quota_bytes':body.quota_bytes} if 'quota_bytes' in body.model_fields_set else {}))
        except PermissionError:raise HTTPException(403,'Owner role required') from None
        return {'ok':True}
    @router.get('/settings')
    def settings_list(ctx=Depends(access)):
        require(ctx,'settings:read');return db.settings()
    @router.put('/settings/{section}')
    def update_settings(section:str,body:SettingsChange,ctx=Depends(access)):
        actor=require(ctx,'settings:write')
        if section=='storage' and ctx[1]['role']!='owner':raise HTTPException(403,'Owner role required')
        try:return db.write_settings(actor,section,body.expected_revision,body.value,body.reason)
        except ValueError:raise HTTPException(422,'Invalid settings value') from None
        except PermissionError:raise HTTPException(403,'Administrative role changed') from None
    @router.get('/jobs')
    def jobs(limit:int=Query(50,ge=1,le=100),offset:int=Query(0,ge=0),ctx=Depends(access)):
        require(ctx,'jobs:read');return db.jobs(limit,offset)
    @router.post('/jobs/{id}/cancel')
    def cancel(id:UUID,body:Change,ctx=Depends(access)):
        try:return db.cancel(require(ctx,'jobs:cancel'),id,body.reason)
        except PermissionError:raise HTTPException(403,'Administrative role changed') from None
    @router.post('/storage/test')
    def storage_test(body:Change,ctx=Depends(access)):
        from s3geo_public.storage import StorageService
        actor=require(ctx,'storage:test')
        try:result=StorageService(settings).test_connection()
        except Exception:
            db.storage_test_event(actor,body.reason,False)
            raise HTTPException(502,detail={'code':'storage_connection_failed'}) from None
        db.storage_test_event(actor,body.reason,True)
        return result
    @router.get('/audit')
    def audit(limit:int=Query(50,ge=1,le=100),offset:int=Query(0,ge=0),ctx=Depends(access)):
        require(ctx,'audit:read');return db.events(limit,offset)
    return router
