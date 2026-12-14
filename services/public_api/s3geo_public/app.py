"""Fail-closed public entrypoint. GIS endpoints are added only after ownership enforcement."""
from fastapi import FastAPI, Depends, HTTPException, Request, Response
from jwt import PyJWKClient
from starlette.concurrency import run_in_threadpool
from s3geo_public.auth import TokenValidator, AuthenticationError
from s3geo_public.settings import Settings

SCOPES = ['projects:read','datasets:read','analysis:preview','analysis:run','results:read']

def create_app(settings: Settings | None = None) -> FastAPI:
    if settings is None:
        settings = Settings()
        settings.require_production()
    app = FastAPI(title='S3Geo Public API', docs_url=None, redoc_url=None, openapi_url=None)
    keys = PyJWKClient(settings.issuer+'/protocol/openid-connect/certs', timeout=5)
    validator = TokenValidator(settings.issuer, settings.audience,
        lambda token: keys.get_signing_key_from_jwt(token).key)
    from s3geo_public.workbench_ui import attach as attach_workbench_ui
    attach_workbench_ui(app,settings)
    app.state.settings = settings
    app.state.validator = validator
    from s3geo_public.store import Store
    from s3geo_public.sessions import Sessions
    from s3geo_public.oidc import OIDC
    from s3geo_public.auth import Principal
    store = Store(settings.database_url) if settings.database_url else None
    sessions = Sessions(store, settings.session_key) if store and settings.session_key else None
    oidc = OIDC(settings, keys)
    app.state.oidc = oidc
    app.state.store = store
    metadata_url = settings.audience.rsplit('/',1)[0]+'/.well-known/oauth-protected-resource/mcp'

    async def principal(request: Request):
        request.state.auth_method = None
        request.state.mfa_verified = False
        scheme, _, token = request.headers.get('authorization','').partition(' ')
        user = None
        if scheme.lower() == 'bearer' and token:
            try:
                if token.startswith('s3geo_') and store and settings.token_pepper:
                    found = await run_in_threadpool(store.token_owner,token,settings.token_pepper)
                    if found: user=Principal(__import__('uuid').UUID(found[0]),found[0],settings.issuer,found[1])
                else:
                    user=await run_in_threadpool(validator.validate, token)
            except AuthenticationError: pass
        elif sessions:
            def refresh(value):
                try:
                    validator.validate(value['tokens']['access_token'])
                except AuthenticationError:
                    try:
                        tokens=oidc.exchange(grant_type='refresh_token',refresh_token=value['tokens']['refresh_token'])
                        validator.validate(tokens['access_token'])
                        value['tokens'].update(tokens)
                    except Exception:return None
                return value
            value=await run_in_threadpool(sessions.refreshed,request.cookies.get('__Host-s3geo',''),refresh)
            if value:
                user=await run_in_threadpool(validator.validate,value['tokens']['access_token'])
                request.state.auth_method='browser_session'
                request.state.mfa_verified=user.mfa_verified
                request.state.csrf=value['csrf']
                if request.method not in ('GET','HEAD','OPTIONS'):
                    import hmac
                    if request.headers.get('origin') != __import__('s3geo_public.web',fromlist=['request_origin']).request_origin(request,settings) or not hmac.compare_digest(request.headers.get('x-csrf-token',''),value['csrf']):
                        raise HTTPException(403,detail={'code':'csrf_required'})
        if user and (not store or not await run_in_threadpool(store.is_disabled,str(user.user_id))):
            return user
        raise HTTPException(401, detail={'code':'unauthenticated','message':'Sign in is required'},
            headers={'WWW-Authenticate':f'Bearer resource_metadata="{metadata_url}"', 'Cache-Control':'no-store'})

    from s3geo_public.boundary import Boundary
    app.add_middleware(Boundary,principal=principal)
    app.state.principal = principal
    from s3geo_public.product import routes as product_routes
    app.include_router(product_routes(settings,store,principal))
    if sessions:
        from s3geo_public.web import routes
        app.include_router(routes(settings,sessions,oidc,validator,principal))
        from s3geo_public.resources import routes as resource_routes
        app.include_router(resource_routes(settings,store,principal))
        from s3geo_public.workbench_gateway import routes as workbench_routes
        app.include_router(workbench_routes(settings,store,principal))
        from s3geo_public.admin import routes as admin_routes
        app.include_router(admin_routes(settings,store,principal))

    from fastapi.responses import JSONResponse
    from s3geo_public.store import NotFound, Conflict, QuotaExceeded
    for error, code, name in [(NotFound,404,'not_found'),(Conflict,409,'conflict'),(QuotaExceeded,429,'quota_exceeded')]:
        def handler(request, exc, code=code, name=name):
            return JSONResponse({'detail':{'code':name}},status_code=code,headers={'Cache-Control':'no-store'})
        app.add_exception_handler(error,handler)

    @app.get('/health')
    @app.get('/api/v1/health')
    def health():
        return {'status':'ok'}

    @app.get('/.well-known/oauth-protected-resource')
    @app.get('/.well-known/oauth-protected-resource/mcp')
    def metadata():
        return {'resource':settings.audience,'authorization_servers':[settings.issuer],
                'scopes_supported':SCOPES,'bearer_methods_supported':['header']}

    @app.get('/api/v1/auth/me')
    def me(request: Request, response: Response, user=Depends(principal)):
        response.headers['Cache-Control'] = 'no-store'
        return {'user_id':str(user.user_id),'scopes':sorted(user.scopes),'csrf_token':getattr(request.state,'csrf',None)}

    if store:
        from s3geo_public.mcp_server import attach
        attach(app,settings,store,principal)
    else:
        @app.api_route('/mcp', methods=['POST','GET','DELETE'])
        def mcp_unavailable(user=Depends(principal)):
            raise HTTPException(503, detail={'code':'not_ready','message':'Service is not ready for publication'})
    return app
