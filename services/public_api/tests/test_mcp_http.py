import asyncio
import os
from uuid import uuid4
import pytest
from fastapi.testclient import TestClient
from s3geo_public.app import create_app
from s3geo_public.settings import Settings
from s3geo_public.store import Store
from s3geo_public.auth import Principal

def test_real_sdk_mcp_discovery_and_tool_call(monkeypatch):
    url=os.getenv('S3GEO_TEST_DATABASE_URL')
    if not url:pytest.skip('isolated PostgreSQL required')
    settings=Settings(issuer='https://auth.s3geo.com/realms/s3geo',audience='https://mcp.s3geo.com/mcp',database_url=url)
    store=Store(url);store.migrate()
    user=Principal(uuid4(),'alice',settings.issuer,frozenset(['projects:read']))
    store.create_resource(str(user.user_id),'project',{'name':'تهران'})
    app=create_app(settings)
    monkeypatch.setattr(app.state.validator,'validate',lambda token:user)
    async def run():
        import httpx2
        from mcp.client.streamable_http import streamable_http_client
        from mcp.client.session import ClientSession
        async with app.router.lifespan_context(app):
            async with httpx2.AsyncClient(transport=httpx2.ASGITransport(app=app),headers={'Authorization':'Bearer test'}) as http:
                async with streamable_http_client('https://mcp.s3geo.com/mcp',http_client=http) as (read,write,*_):
                    async with ClientSession(read,write) as session:
                        await session.initialize()
                        tools=await session.list_tools()
                        assert [t.name for t in tools.tools]==['list_projects']
                        result=await session.call_tool('list_projects',{})
                        assert not result.is_error
                        assert result.structured_content['items'][0]['data']['name']=='تهران'
                        denied=await session.call_tool('run_analysis',{})
                        assert denied.is_error
    asyncio.run(run())
