"""Provider budgets are UTC daily requests, including failed and repair attempts."""
import os
from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4
import pytest
from s3geo_public.store import Store, QuotaExceeded

@pytest.fixture
def budget():
    url=os.getenv('S3GEO_TEST_DATABASE_URL')
    if not url:pytest.skip('Isolated PostgreSQL required')
    store=Store(url);store.migrate();owner=str(uuid4())
    store.create_resource(owner,'project',{'name':'Budget'})
    return store,owner

def set_limit(store,limit):
    from psycopg.types.json import Jsonb
    with store.connection() as c:
        c.execute("INSERT INTO admin_settings(section,revision,value,actor_id,reason) VALUES ('execution',(SELECT coalesce(max(revision),0)+1 FROM admin_settings WHERE section='execution'),%s,%s,'Test policy')",(Jsonb({'model_requests_per_day':limit}),uuid4()))

def test_model_daily_quota_atomic_across_parallel_calls_and_live_limit(budget):
    from s3geo_public.model_usage import ModelUsage
    store,owner=budget;set_limit(store,3)
    def attempt(_):
        try:ModelUsage(store,owner).charge();return True
        except QuotaExceeded:return False
    with ThreadPoolExecutor(max_workers=8) as pool:results=list(pool.map(attempt,range(12)))
    assert sum(results)==3
    set_limit(store,4);ModelUsage(store,owner).charge()
    with pytest.raises(QuotaExceeded):ModelUsage(store,owner).charge()
    ModelUsage(store,str(store.create_resource(str(uuid4()),'project',{})['owner_id'])).charge()

def test_model_daily_quota_disabled_and_zero_limit_fail_closed(budget):
    from s3geo_public.model_usage import ModelUsage
    store,owner=budget;set_limit(store,0)
    with pytest.raises(QuotaExceeded):ModelUsage(store,owner).charge()
    set_limit(store,2);store.disable(owner)
    from s3geo_public.store import NotFound
    with pytest.raises(NotFound):ModelUsage(store,owner).charge()

def test_provider_transport_requires_trusted_usage_before_network():
    from s3geo_public.llm_client import HostLLMClient
    from orchestrator.planning.llm_spec_generator import LLMSpecGenerationError
    client=HostLLMClient(api_key='test',base_url='http://127.0.0.1:1',model='test')
    with pytest.raises(LLMSpecGenerationError,match='quota context'):client.complete([])

def test_provider_each_attempt_charged_including_failures_and_quota_blocks_network(budget):
    import threading
    from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
    from orchestrator.planning.llm_spec_generator import LLMSpecGenerationError
    from s3geo_public.llm_client import HostLLMClient
    from s3geo_public.model_usage import ModelUsage
    store,owner=budget;set_limit(store,2);received=[]
    class Handler(BaseHTTPRequestHandler):
        def log_message(self,*args):pass
        def do_POST(self):
            received.append(self.path);self.send_response(503);self.end_headers()
    server=ThreadingHTTPServer(('127.0.0.1',0),Handler)
    thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
    try:
        client=HostLLMClient(api_key='fixture',base_url=f'http://127.0.0.1:{server.server_port}',model='fixture',usage=ModelUsage(store,owner))
        for _ in range(2):
            with pytest.raises(LLMSpecGenerationError):client.complete([])
        with pytest.raises(QuotaExceeded):client.complete([])
        assert received==['/chat/completions']*2
        with store.connection() as c:assert c.execute('SELECT requests FROM model_request_usage WHERE owner_id=%s',(owner,)).fetchone()['requests']==2
    finally:server.shutdown();server.server_close();thread.join()

def test_preview_repairs_are_individual_provider_requests(budget):
    import json,threading
    from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
    from s3geo_public.settings import Settings
    from s3geo_public.model_usage import ModelUsage
    from s3geo_public.plan_preview import preview_layers
    store,owner=budget;set_limit(store,2);received=[]
    spec={'raw_query':'Find centroids','goal':'Centroids','entities':[{'ref':'layer_1','kind':'vector'}],
          'operations':[{'op':'centroids','inputs':{'vector':'layer_1'},'params':{},'output':'centers'}],
          'outputs':[{'kind':'vector_layer','source':'centers','config':{}}]}
    class Handler(BaseHTTPRequestHandler):
        def log_message(self,*args):pass
        def do_POST(self):
            received.append(json.loads(self.rfile.read(int(self.headers['Content-Length']))))
            content='{}' if len(received)==1 else json.dumps(spec)
            body=json.dumps({'choices':[{'message':{'content':content}}]}).encode()
            self.send_response(200);self.send_header('Content-Length',str(len(body)));self.end_headers();self.wfile.write(body)
    server=ThreadingHTTPServer(('127.0.0.1',0),Handler)
    thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
    try:
        settings=Settings(issuer='https://auth.example/realm',audience='https://mcp.example/mcp',llm_api_key='fixture').model_copy(update={'llm_base_url':f'http://127.0.0.1:{server.server_port}'})
        data={'type':'FeatureCollection','features':[{'type':'Feature','properties':{},'geometry':{'type':'Point','coordinates':[51,35]}}]}
        policy={'execution':{'llm_enabled':True},'capabilities':{'disabled_capabilities':[]}}
        result=preview_layers('Find centroids',{'layer_1':data},settings,policy,usage=ModelUsage(store,owner,purpose='preview'))
        assert result['can_run'] is True
        assert len(received)==2
        with pytest.raises(QuotaExceeded):preview_layers('Find centroids',{'layer_1':data},settings,policy,usage=ModelUsage(store,owner,purpose='preview'))
        assert len(received)==2
    finally:server.shutdown();server.server_close();thread.join()

def test_model_preflight_never_charges_and_exhaustion_is_live(budget):
    from s3geo_public.model_usage import ModelUsage
    store,owner=budget;set_limit(store,1)
    usage=ModelUsage(store,owner)
    usage.ensure_available();usage.ensure_available();usage.charge()
    with pytest.raises(QuotaExceeded):usage.ensure_available()

def test_model_daily_budget_uses_utc_day_and_persists_across_clients(budget):
    from s3geo_public.model_usage import ModelUsage
    store,owner=budget;set_limit(store,1)
    with store.connection() as c:
        c.execute("INSERT INTO model_request_usage(owner_id,usage_day,requests) VALUES (%s,(CURRENT_TIMESTAMP AT TIME ZONE 'UTC')::date-1,999)",(owner,))
    ModelUsage(store,owner).charge()
    with pytest.raises(QuotaExceeded):ModelUsage(Store(store.url),owner).charge()
    with store.connection() as c:assert c.execute('SELECT count(*) AS n FROM model_request_usage WHERE owner_id=%s',(owner,)).fetchone()['n']==2
