import asyncio
from starlette.requests import Request
from s3geo_public.boundary import Boundary

def test_streamed_body_is_bounded_without_content_length():
    messages=[]
    async def principal(request):return None
    async def app(scope,receive,send):
        from starlette.exceptions import HTTPException
        from starlette.responses import JSONResponse
        try:
            while (await receive()).get('more_body'):pass
        except HTTPException as e:
            await JSONResponse({},status_code=e.status_code)(scope,receive,send)
    chunks=iter([{'type':'http.request','body':b'x'*300000,'more_body':True}]*2)
    async def receive():return next(chunks)
    async def send(value):messages.append(value)
    scope={'type':'http','path':'/api/v1/test','method':'POST','scheme':'https','headers':[],'query_string':b''}
    asyncio.run(Boundary(app,principal)(scope,receive,send))
    assert messages[0]['status']==413
    assert (b'cache-control',b'no-store') in messages[0]['headers']

def test_upload_slots_are_reserved_before_authentication_await():
    messages=[]
    async def run():
        gate=asyncio.Event();started=0
        async def principal(request):
            nonlocal started
            started+=1
            await gate.wait()
        async def app(scope,receive,send):
            from starlette.responses import JSONResponse
            await JSONResponse({})(scope,receive,send)
        boundary=Boundary(app,principal)
        async def receive():return {'type':'http.request','body':b'','more_body':False}
        async def send(value):
            if value['type']=='http.response.start':messages.append(value['status'])
        scope={'type':'http','path':'/api/v1/uploads/vector','method':'POST','scheme':'https','headers':[],'query_string':b''}
        tasks=[asyncio.create_task(boundary(dict(scope),receive,send)) for _ in range(10)]
        await asyncio.sleep(.05)
        gate.set();await asyncio.gather(*tasks)
        assert started==2
        assert messages.count(429)==8
        assert boundary.uploads==0
    asyncio.run(run())
