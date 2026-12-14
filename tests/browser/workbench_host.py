import json,sys
from pathlib import Path
from uuid import uuid4
from cryptography.fernet import Fernet
from s3geo_public.app import create_app
from s3geo_public.settings import Settings
from s3geo_public.sessions import Sessions
from s3geo_public.auth import Principal
from s3geo_public.store import Store
import uvicorn
def main():
    url='postgresql://araz@127.0.0.1:55483/postgres'
    s=Settings(issuer='https://auth.example/realms/test',audience='https://mcp.example/mcp',database_url=url,session_key=Fernet.generate_key().decode(),token_pepper='test-only'*8,web_client_secret='test-only',web_origins=('https://localhost:8449',),runtime_dir='/tmp/s3geo-adapter-browser/runtime',workbench_artifact_dir='/tmp/s3geo-workbench-080')
    store=Store(url);store.migrate();owner=str(uuid4())
    with store.connection() as c:store.lock_owner(c,owner)
    app=create_app(s);app.state.validator.validate=lambda token:Principal(__import__('uuid').UUID(owner),'browser-test',s.issuer,frozenset(['projects:read','datasets:read','analysis:run','analysis:preview','results:read']))
    cookie=Sessions(store,s.session_key).create({'tokens':{'access_token':'fixture-only'},'csrf':'browser-csrf'},owner)
    Path('/tmp/s3geo-adapter-browser/session.json').write_text(json.dumps({'cookie':cookie,'owner':owner}))
    uvicorn.run(app,host='127.0.0.1',port=8449,ssl_keyfile='/tmp/s3geo-adapter-browser/key.pem',ssl_certfile='/tmp/s3geo-adapter-browser/cert.pem')

if __name__=='__main__':main()
