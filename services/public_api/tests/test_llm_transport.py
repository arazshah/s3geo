import threading
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
import pytest
from orchestrator.planning.llm_spec_generator import LLMSpecGenerationError


def test_provider_redirect_never_receives_authorization():
    from s3geo_public.llm_client import HostLLMClient
    received=[]
    class Handler(BaseHTTPRequestHandler):
        def log_message(self,*args):pass
        def do_POST(self):
            received.append(self.path)
            self.send_response(302);self.send_header('Location','http://127.0.0.1:'+str(self.server.server_port)+'/stolen');self.end_headers()
        def do_GET(self):received.append(self.path);self.send_response(200);self.end_headers()
    server=ThreadingHTTPServer(('127.0.0.1',0),Handler);thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
    try:
        from types import SimpleNamespace
        client=HostLLMClient(usage=SimpleNamespace(charge=lambda:None),api_key='fixture-key',base_url='http://127.0.0.1:'+str(server.server_port),model='test')
        with pytest.raises(LLMSpecGenerationError):client.complete([{'role':'user','content':'hello'}])
        assert received==['/chat/completions']
    finally:server.shutdown();server.server_close();thread.join()


def test_missing_explicit_provider_key_never_uses_ambient_key(monkeypatch):
    from s3geo_public.llm_client import HostLLMClient
    monkeypatch.setenv('LLM_API_KEY','ambient-key-must-not-leak')
    client=HostLLMClient(api_key=None,base_url='https://other.example.com/v1',model='test')
    assert not client.api_key
