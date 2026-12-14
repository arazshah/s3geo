"""Authenticate uploads before multipart parsing; bound streamed bodies and concurrent spools."""
from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.exceptions import HTTPException

class Boundary:
    def __init__(self,app,principal):self.app=app;self.principal=principal;self.uploads=0
    async def __call__(self,scope,receive,send):
        upload=scope['type']=='http' and scope['path'].startswith(('/api/v1/uploads/','/api/spatial/uploads/'))
        if upload:
            if self.uploads>=2:
                return await JSONResponse({'detail':{'code':'upload_busy'}},status_code=429,headers={'Cache-Control':'no-store'})(scope,receive,send)
            self.uploads+=1
        try:return await self._handle(scope,receive,send)
        finally:
            if upload:self.uploads-=1

    async def _handle(self,scope,receive,send):
        if scope['type']!='http':return await self.app(scope,receive,send)
        path=scope['path'];upload=path.startswith(('/api/v1/uploads/','/api/spatial/uploads/'))
        private=path.startswith('/api/') or path.rstrip('/')=='/mcp'
        limit=101*1024*1024 if upload else 512*1024
        request=Request(scope,receive)
        if upload:
            try:await self.principal(request)
            except HTTPException as exc:
                return await JSONResponse({'detail':exc.detail},status_code=exc.status_code,headers=exc.headers)(scope,receive,send)
        try:
            length=int(request.headers.get('content-length','0'))
            if length<0 or length>limit:
                return await JSONResponse({'detail':{'code':'body_too_large'}},status_code=413)(scope,receive,send)
        except ValueError:
            return await JSONResponse({'detail':{'code':'invalid_content_length'}},status_code=400)(scope,receive,send)
        total=0
        async def bounded_receive():
            nonlocal total
            message=await receive()
            total+=len(message.get('body',b''))
            if total>limit:raise HTTPException(413,detail={'code':'body_too_large'})
            return message
        async def private_send(message):
            if private and message['type']=='http.response.start':
                message=dict(message)
                message['headers']=[(k,v) for k,v in message.get('headers',[]) if k.lower()!=b'cache-control']+[(b'cache-control',b'no-store')]
            await send(message)
        await self.app(scope,bounded_receive,private_send)
