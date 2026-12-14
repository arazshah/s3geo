"""Bounded provider HTTP transport; never follow redirects carrying credentials."""
import json
import urllib.error
import urllib.request
from orchestrator.planning.llm_spec_generator import OpenAICompatibleLLMClient, LLMSpecGenerationError

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):return None

class HostLLMClient(OpenAICompatibleLLMClient):
    def __init__(self,*,api_key,base_url,model,timeout=30,usage=None):
        self.api_key=api_key or ''
        self.base_url=base_url.rstrip('/')
        self.model=model
        self.timeout=timeout
        self.usage=usage

    def complete(self,messages,**kwargs):
        if not self.api_key:raise LLMSpecGenerationError('The central model provider is not configured.')
        if self.usage is None:raise LLMSpecGenerationError('A trusted central model quota context is required.')
        payload={'model':kwargs.get('model') or self.model,'messages':messages,
                 'temperature':kwargs.get('temperature',0.1),
                 'response_format':kwargs.get('response_format',{'type':'json_object'}),
                 'max_tokens':min(int(kwargs.get('max_tokens') or 4096),4096)}
        request=urllib.request.Request(self.base_url.rstrip('/')+'/chat/completions',data=json.dumps(payload).encode(),headers={'Content-Type':'application/json','Authorization':'Bearer '+self.api_key},method='POST')
        # Charge immediately before each attempt; never refund unknown usage.
        self.usage.charge()
        try:
            with urllib.request.build_opener(NoRedirect()).open(request,timeout=self.timeout) as response:
                body=response.read(4*1024*1024+1)
                if len(body)>4*1024*1024:raise ValueError('Response too large')
            value=json.loads(body)['choices'][0]['message']['content']
            if not isinstance(value,str):raise ValueError('Invalid content')
            return value
        except (urllib.error.URLError,ValueError,KeyError,IndexError,TypeError) as exc:
            raise LLMSpecGenerationError('The central model request failed.') from None
