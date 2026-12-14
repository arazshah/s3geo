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
    def vault(ctx):
        require(ctx,'settings:write')
        if ctx[1]['role']!='owner':raise HTTPException(403,'Owner role required')
        from s3geo_public.integrations import IntegrationStore
        return IntegrationStore(store,settings.session_key)
    @router.get('/integrations')
    def integrations(ctx=Depends(access)):
        return vault(ctx).list()
    @router.put('/integrations/{section}')
    def integration_write(section:str,body:SettingsChange,ctx=Depends(access)):
        manager=vault(ctx)
        if section not in ('smtp','llm','s3'):raise HTTPException(422,'Unknown integration')
        try:return manager.write(str(ctx[0].user_id),section,body.expected_revision,body.value,body.reason)
        except ValueError:raise HTTPException(422,'Invalid integration settings') from None
        except PermissionError:raise HTTPException(403,'Owner role required') from None
    @router.post('/integrations/smtp/sync')
    def integration_sync(body:SettingsChange,ctx=Depends(access)):
        manager=vault(ctx);actor=str(ctx[0].user_id)
        try:return manager.sync_smtp(actor,body.expected_revision,body.reason,settings)
        except Conflict:raise
        except PermissionError:raise HTTPException(403,'Owner role required') from None
        except Exception:
            with store.connection() as c:db.audit(c,actor,'integration_identity_sync','smtp',body.reason,body.expected_revision,outcome='failure')
            raise HTTPException(502,'Identity SMTP synchronization failed; check server bootstrap and saved configuration') from None
    @router.post('/integrations/{section}/test')
    def integration_test(section:str,body:Change,ctx=Depends(access)):
        manager=vault(ctx)
        actor=str(ctx[0].user_id)
        if section not in ('smtp','llm','s3'):raise HTTPException(422,'Unknown integration')
        _,value=manager.read(section)
        if not value:raise HTTPException(422,'Save integration settings first')
        try:
            if section=='smtp':
                import smtplib,ssl
                if not value['starttls'] and value['port']!=465:raise ValueError('TLS required')
                factory=smtplib.SMTP_SSL if value['port']==465 else smtplib.SMTP
                options={'timeout':10}
                if value['port']==465:options['context']=ssl.create_default_context()
                with factory(value['host'],value['port'],**options) as connection:
                    connection.ehlo()
                    if value['port']!=465:
                        connection.starttls(context=ssl.create_default_context());connection.ehlo()
                    if value.get('username'):connection.login(value['username'],value.get('password',''))
                result={'ok':True,'identity_email_ready':False,'status':'connection_verified_identity_sync_required'}
            elif section=='llm':
                from s3geo_public.llm_client import HostLLMClient
                from s3geo_public.model_usage import ModelUsage
                HostLLMClient(usage=ModelUsage(store,actor,purpose='admin_test'),api_key=value.get('api_key'),base_url=value['base_url'],model=value['model'],timeout=10).complete([{'role':'user','content':'Return a JSON object with ok=true.'}],max_tokens=32)
                result={'ok':True,'status':'provider_connection_verified'}
            else:
                from s3geo_public.storage import StorageService
                result=StorageService(settings).test_connection()
        except Exception:
            with store.connection() as c:db.audit(c,actor,'integration_test',section,body.reason,outcome='failure')
            raise HTTPException(502,'Integration connection test failed') from None
        with store.connection() as c:db.audit(c,actor,'integration_test',section,body.reason,outcome='success')
        return result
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
