import json
from types import SimpleNamespace
import pytest
from s3geo_public.planning import generate_plan
from s3geo_public.plan_preview import preview_layers


def plan_spec():
    return {'raw_query':'Find centroids','goal':'Centroids','entities':[{'ref':'layer_1','kind':'vector'}],
            'operations':[{'op':'centroids','inputs':{'vector':'layer_1'},'params':{},'output':'centers'}],
            'outputs':[{'kind':'vector_layer','source':'centers','config':{}}]}

def test_preview_generates_validated_core_plan_without_execution(monkeypatch):
    from orchestrator.planning import llm_spec_generator as llm
    from orchestrator.planning.dag_executor import DagExecutor
    from s3geo_public.settings import Settings
    monkeypatch.setattr('s3geo_public.llm_client.HostLLMClient',lambda **kwargs:llm.StaticLLMClient(json.dumps(plan_spec())))
    def forbidden(*args,**kwargs):raise AssertionError('Preview must never execute capabilities')
    monkeypatch.setattr(DagExecutor,'execute',forbidden)
    settings=Settings(issuer='https://auth.example/realm',audience='https://mcp.example/mcp',llm_api_key='test-only')
    data={'type':'FeatureCollection','features':[{'type':'Feature','properties':{},'geometry':{'type':'Point','coordinates':[51,35]}}]}
    result=preview_layers('Find centroids',{'layer_1':data},settings,{'execution':{'llm_enabled':True},'capabilities':{'disabled_capabilities':[]}})
    assert result['validation_only'] is False
    assert result['can_run'] is True
    assert result['operations']==[{'name':'centroids','inputs':{'vector':'layer_1'},'params':{},'output':'centers'}]
    assert result['executable_plan']['goal']=='Centroids'
    with pytest.raises(ValueError,match='capability'):
        preview_layers('Find centroids',{'layer_1':data},settings,{'execution':{'llm_enabled':True},'capabilities':{'disabled_capabilities':['extract_centroids']}})


def test_preview_slots_limit_users_and_global_capacity():
    import os
    from uuid import uuid4
    from s3geo_public.store import Store,Conflict
    from s3geo_public.plan_preview import preview_slots
    url=os.getenv('S3GEO_TEST_DATABASE_URL')
    if not url:pytest.skip('PostgreSQL required')
    store=Store(url);first,second,third=uuid4(),uuid4(),uuid4()
    with preview_slots(store,first):
        with pytest.raises(Conflict):
            with preview_slots(store,first):raise AssertionError('Duplicate owner admitted')
        with preview_slots(store,second):
            with pytest.raises(Conflict):
                with preview_slots(store,third):raise AssertionError('Third global preview admitted')
    with preview_slots(store,first):pass


def test_preview_dispatch_is_bounded_and_cleans_workspace(monkeypatch,tmp_path):
    import os
    from uuid import uuid4
    from pathlib import Path
    from s3geo_public.store import Store
    from s3geo_public.plan_preview import preview_plan,preview_execute
    url=os.getenv('S3GEO_TEST_DATABASE_URL')
    if not url:pytest.skip('PostgreSQL required')
    roots=[]
    def isolated(job,root,timeout,executor):
        roots.append(Path(root));assert timeout==60;assert executor is preview_execute
        assert 'api_key' not in str(job)
        return {'can_run':True,'validation_only':False},None
    monkeypatch.setattr('s3geo_public.worker.run_isolated',isolated)
    settings=SimpleNamespace(runtime_dir=str(tmp_path),llm_api_key='do-not-serialize')
    body=SimpleNamespace(project_id=uuid4(),dataset_ids=[uuid4()],query='Find centroids')
    result=preview_plan(settings,Store(url),uuid4(),body,{'execution':{'timeout_seconds':120}})
    assert result['can_run'] is True
    assert roots and not roots[0].exists()
