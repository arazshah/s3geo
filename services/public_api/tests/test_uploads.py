import json
from test_web_auth import web,login

def test_upload_only_owned_project_and_valid_geojson(web):
    client,store=web;login(client)
    me=client.get('/api/v1/auth/me').json()
    headers={'Origin':'https://mcp.s3geo.com','X-CSRF-Token':me['csrf_token']}
    project=client.post('/api/v1/projects',json={'name':'one'},headers=headers).json()
    data={'type':'FeatureCollection','features':[{'type':'Feature','geometry':{'type':'Point','coordinates':[51.4,35.7]},'properties':{'name':'one'}}]}
    response=client.post('/api/v1/uploads/vector',data={'project_id':project['id']},files={'file':('map.geojson',json.dumps(data),'application/geo+json')},headers=headers)
    assert response.status_code==201
    assert 'storage_key' not in response.text
    listing=client.get('/api/v1/projects/'+project['id']+'/data-sources')
    assert 'storage_key' not in listing.text
    invalid=client.post('/api/v1/uploads/vector',data={'project_id':project['id']},files={'file':('map.geojson','{"type":"FeatureCollection","features":["invalid"]}','application/geo+json')},headers=headers)
    assert invalid.status_code==422

def test_cookie_session_origin_is_not_taken_from_host_or_forwarded_headers(web):
    client,store=web
    response=client.get('/api/v1/auth/login',headers={'Host':'evil.example'},follow_redirects=False)
    assert response.status_code==400

def test_anonymous_multipart_rejected_before_body_is_read(web):
    import asyncio
    client,store=web
    calls=[];messages=[]
    async def receive():calls.append(True);return {'type':'http.request','body':b'bad','more_body':False}
    async def send(message):messages.append(message)
    scope={'type':'http','http_version':'1.1','method':'POST','scheme':'https','path':'/api/v1/uploads/vector','raw_path':b'/api/v1/uploads/vector','query_string':b'', 'headers':[(b'host',b'mcp.s3geo.com'),(b'content-type',b'multipart/form-data; boundary=a')],'server':('mcp.s3geo.com',443),'client':('127.0.0.1',1),'root_path':''}
    asyncio.run(client.app(scope,receive,send))
    assert messages[0]['status']==401
    assert not calls
