import logging
import base64
import hashlib
import hmac
import secrets
from urllib.parse import urlencode
from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import RedirectResponse
from s3geo_public.sessions import safe_return_path

COOKIE='__Host-s3geo'
FLOW='__Host-s3geo-flow'

def routes(settings,sessions,oidc,validator,principal):
    router=APIRouter(prefix='/api/v1/auth')

    @router.get('/login')
    def login(request:Request,return_to:str='/account'):
        origin=request_origin(request,settings)
        state=secrets.token_urlsafe(32);verifier=secrets.token_urlsafe(48);nonce=secrets.token_urlsafe(32)
        value={'state':state,'verifier':verifier,'nonce':nonce,'return_to':safe_return_path(return_to),'redirect_uri':origin+'/api/v1/auth/callback'}
        cookie=sessions.create(value,seconds=600)
        challenge=base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip('=')
        auth_params={'response_type':'code',
            'client_id':settings.web_client_id,'redirect_uri':value['redirect_uri'],'scope':'openid projects:read datasets:read analysis:preview analysis:run results:read',
            'state':state,'nonce':nonce,'code_challenge':challenge,'code_challenge_method':'S256'}
        if value['return_to']=='/admin' or value['return_to'].startswith('/admin/'):
            auth_params.update(prompt='login',max_age='0')
        response=RedirectResponse(oidc.base+'/auth?'+urlencode(auth_params),status_code=302)
        response.set_cookie(FLOW,cookie,secure=True,httponly=True,samesite='lax',max_age=600,path='/')
        response.headers['Cache-Control']='no-store'
        return response

    @router.get('/callback')
    def callback(request:Request,code:str='',state:str=''):
        flow=sessions.consume(request.cookies.get(FLOW))
        if not flow or not state or not hmac.compare_digest(flow['state'],state) or not code:
            raise HTTPException(400,'Invalid sign-in request')
        stage='token_exchange'
        try:
            tokens=oidc.exchange(grant_type='authorization_code',code=code,code_verifier=flow['verifier'],redirect_uri=flow['redirect_uri'])
            stage='id_token_validation'
            oidc.verify_id(tokens['id_token'],flow['nonce'])
            stage='access_token_validation'
            user=validator.validate(tokens['access_token'])
            stage='account_status'
            if sessions.store.is_disabled(str(user.user_id)):raise ValueError()
        except Exception as exc:
            logging.getLogger(__name__).warning('OIDC callback failed stage=%s exception=%s',stage,type(exc).__name__)
            raise HTTPException(400,'Sign-in could not be verified') from None
        old=request.cookies.get(COOKIE)
        sessions.revoke(old)
        cookie=sessions.create({'tokens':tokens,'csrf':secrets.token_urlsafe(32)},str(user.user_id))
        response=RedirectResponse(flow['return_to'],status_code=303)
        response.set_cookie(COOKIE,cookie,secure=True,httponly=True,samesite='lax',max_age=28800,path='/')
        response.delete_cookie(FLOW,secure=True,httponly=True,samesite='lax',path='/')
        response.headers['Cache-Control']='no-store'
        return response

    @router.post('/logout')
    async def logout(request:Request):
        await principal(request)
        value=sessions.read(request.cookies.get(COOKIE))
        sessions.revoke(request.cookies.get(COOKIE))
        if value:
            try:oidc.revoke(value['tokens'].get('refresh_token',''))
            except Exception:pass # local session always revoked, issuer token expires within five minutes
        from fastapi.responses import JSONResponse
        response=JSONResponse({'ok':True},headers={'Cache-Control':'no-store'})
        response.delete_cookie(COOKIE,secure=True,httponly=True,samesite='lax',path='/')
        return response
    return router

def request_origin(request,settings):
    from urllib.parse import urlsplit
    host=request.headers.get('host','')
    for origin in settings.web_origins:
        if urlsplit(origin).netloc==host:return origin
    raise HTTPException(400,'Invalid request origin')
