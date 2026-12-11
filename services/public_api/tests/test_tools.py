import os
from uuid import uuid4
import pytest
from s3geo_public.tools import ToolService
from s3geo_public.store import Store,NotFound
from s3geo_public.auth import Principal
from fastapi import HTTPException

@pytest.fixture
def tools():
    url=os.getenv('S3GEO_TEST_DATABASE_URL')
    if not url:pytest.skip('isolated PostgreSQL required')
    s=Store(url);s.migrate()
    return ToolService(s)

def user(scopes):return Principal(uuid4(),'alice','issuer',frozenset(scopes))

def test_tools_enforce_scope_and_ownership(tools):
    a=user(['projects:read','datasets:read','analysis:preview','analysis:run','results:read'])
    project=tools.store.create_resource(str(a.user_id),'project',{'name':'one'})
    assert tools.call(a,'list_projects',{})['items'][0]['id']==str(project['id'])
    b=user(['projects:read','datasets:read'])
    with pytest.raises(NotFound):tools.call(b,'list_datasets',{'project_id':str(project['id'])})
    with pytest.raises(HTTPException):tools.call(b,'run_analysis',{})
    preview=tools.call(a,'preview_analysis',{'project_id':str(project['id']),'dataset_ids':[],'query':'test'})
    assert not preview['can_run']

def test_job_submission_reuses_rest_queue(tools):
    a=user(['analysis:run','results:read'])
    project=tools.store.create_resource(str(a.user_id),'project',{'name':'one'})
    ds=tools.store.create_resource(str(a.user_id),'dataset',{'name':'data','storage_key':'secret','feature_count':1},project['id'])
    args={'project_id':str(project['id']),'dataset_ids':[str(ds['id'])],'query':'buffer 500m','idempotency_key':'one'}
    job=tools.call(a,'run_analysis',args)
    assert tools.call(a,'get_analysis_status',{'job_id':job['id']})['status']=='queued'
