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

def test_raster_upload_preview_and_foreign_resource_denied(web,tmp_path):
    import numpy as np
    import rasterio
    from rasterio.transform import from_origin
    from uuid import uuid4
    client,store=web;login(client)
    me=client.get('/api/v1/auth/me').json()
    headers={'Origin':'https://mcp.s3geo.com','X-CSRF-Token':me['csrf_token']}
    project=client.post('/api/v1/projects',json={'name':'raster'},headers=headers).json()
    path=tmp_path/'input.tif'
    with rasterio.open(path,'w',driver='GTiff',width=2,height=2,count=1,dtype='uint8',crs='EPSG:4326',transform=from_origin(50,36,0.1,0.1)) as target:
        target.write(np.array([[1,2],[3,4]],dtype='uint8'),1)
    response=client.post('/api/v1/uploads/raster',data={'project_id':project['id']},files={'file':('input.tif',path.read_bytes(),'image/tiff')},headers=headers)
    assert response.status_code==201
    resource=response.json();assert resource['data']['previewable']
    preview=client.get('/api/v1/data-sources/'+str(resource['id'])+'/preview.png')
    assert preview.status_code==200 and preview.headers['content-type']=='image/png'
    assert preview.content.startswith(b'\x89PNG')
    foreign=store.create_resource(str(uuid4()),'dataset',{'format':'geotiff'})
    assert client.get('/api/v1/data-sources/'+str(foreign['id'])+'/preview.png').status_code==404

def test_small_owner_quota_accepts_small_upload_and_rejects_remaining_overflow(web):
    client,store=web;login(client)
    me=client.get('/api/v1/auth/me').json();owner=me['user_id']
    headers={'Origin':'https://mcp.s3geo.com','X-CSRF-Token':me['csrf_token']}
    project=client.post('/api/v1/projects',json={'name':'small quota'},headers=headers).json()
    with store.connection() as c:c.execute('UPDATE users SET quota_bytes=1048576 WHERE id=%s',(owner,))
    data=json.dumps({'type':'FeatureCollection','features':[]})
    response=client.post('/api/v1/uploads/vector',data={'project_id':project['id']},files={'file':('small.geojson',data,'application/geo+json')},headers=headers)
    assert response.status_code==201
    store.reserve(owner,1048576-len(data.encode())-10,limit=1048576)
    response=client.post('/api/v1/uploads/vector',data={'project_id':project['id']},files={'file':('overflow.geojson',data,'application/geo+json')},headers=headers)
    assert response.status_code==429
