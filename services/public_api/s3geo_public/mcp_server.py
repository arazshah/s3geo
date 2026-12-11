"""MCP adapter; the same ownership service backs REST and tools."""
import json
from contextlib import asynccontextmanager
from fastapi import HTTPException
from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.concurrency import run_in_threadpool
from mcp.server.lowlevel import Server
from mcp.server.transport_security import TransportSecuritySettings
import mcp_types as types
from s3geo_public.tools import ToolService,SCOPES
from s3geo_public.store import NotFound,Conflict,QuotaExceeded

ID={'type':'string','format':'uuid'}
ANALYSIS={'project_id':ID,'dataset_ids':{'type':'array','items':ID,'maxItems':20},'query':{'type':'string','minLength':1,'maxLength':10000},'operation':{'type':'string','enum':['auto','planned','area_perimeter','buffer','centroid','validate_geometry']},'distance_m':{'type':'number','exclusiveMinimum':0,'maximum':100000}}
PROPERTIES={
 'list_projects':{'cursor':{'type':['string','null']},'limit':{'type':'integer','minimum':1,'maximum':100}},
 'list_datasets':{'project_id':ID,'cursor':{'type':['string','null']},'limit':{'type':'integer','minimum':1,'maximum':100}},
 'describe_dataset':{'dataset_id':ID},'preview_analysis':ANALYSIS,
 'run_analysis':dict(ANALYSIS,idempotency_key={'type':'string','minLength':1,'maxLength':100}),
 'get_analysis_status':{'job_id':ID},'get_analysis_results':{'job_id':ID}}
REQUIRED={'list_projects':[],'list_datasets':['project_id'],'describe_dataset':['dataset_id'],
 'preview_analysis':['project_id','dataset_ids','query'],'run_analysis':['project_id','dataset_ids','query','idempotency_key'],
 'get_analysis_status':['job_id'],'get_analysis_results':['job_id']}

def attach(app,settings,store,principal):
    service=ToolService(store,settings)
    from s3geo_public.admin_settings import effective_section
    def permitted(name):
        policy=effective_section(store,'mcp')
        return policy['enabled'] and (policy['allow_analysis'] or name not in ('run_analysis','preview_analysis'))
    def schema(name):return {'type':'object','properties':PROPERTIES[name],'required':REQUIRED[name],'additionalProperties':False}
    async def list_tools(ctx,params):
        user=await principal(ctx.request)
        return types.ListToolsResult(tools=[types.Tool(name=name,description=name.replace('_',' '),input_schema=schema(name),
            annotations=types.ToolAnnotations(read_only_hint=name!='run_analysis',destructive_hint=False,open_world_hint=False))
            for name in SCOPES if SCOPES[name] in user.scopes and permitted(name)])
    async def call(ctx,params):
        try:
            user=await principal(ctx.request)
            if not permitted(params.name):raise ValueError('Tool is disabled')
            result=await run_in_threadpool(service.call,user,params.name,params.arguments or {})
            return types.CallToolResult(content=[types.TextContent(text=json.dumps(result,ensure_ascii=False))],structured_content=result)
        except (NotFound,Conflict,QuotaExceeded,ValueError,HTTPException) as exc:
            code={NotFound:'not_found',Conflict:'conflict',QuotaExceeded:'quota_exceeded'}.get(type(exc),'invalid_request')
            return types.CallToolResult(content=[types.TextContent(text=code)],is_error=True)
    server=Server('s3geo',version='0.1.0',get_tool_input_schema=lambda name:schema(name) if name in SCOPES else None,
        on_list_tools=list_tools,on_call_tool=call)
    from urllib.parse import urlsplit
    host=urlsplit(settings.audience).netloc
    child=server.streamable_http_app(stateless_http=True,json_response=True,
        max_request_body_size=512*1024,transport_security=TransportSecuritySettings(
            enable_dns_rebinding_protection=True,allowed_hosts=[host],allowed_origins=list(settings.web_origins)))
    previous=app.router.lifespan_context
    @asynccontextmanager
    async def lifespan(main):
        async with previous(main):
            async with child.router.lifespan_context(child):yield
    app.router.lifespan_context=lifespan
    # Authenticate before SDK protocol processing, including modern discovery requests.
    class AuthBoundary:
        async def __call__(self,scope,receive,send):
            if scope['type']=='http' and scope['path'].rstrip('/')=='/mcp':
                try:await principal(Request(scope,receive))
                except HTTPException as exc:
                    await JSONResponse({'detail':exc.detail},status_code=exc.status_code,headers=exc.headers)(scope,receive,send);return
            await child(scope,receive,send)
    app.mount('/',AuthBoundary())
