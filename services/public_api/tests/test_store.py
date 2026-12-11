import os
from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4
import pytest
from s3geo_public.store import Store, NotFound, Conflict, QuotaExceeded

@pytest.fixture
def store():
    url = os.environ.get('S3GEO_TEST_DATABASE_URL')
    if not url:
        pytest.skip('Set S3GEO_TEST_DATABASE_URL to an isolated PostgreSQL database')
    s = Store(url)
    s.migrate()
    return s

def test_resources_are_owned_and_deleted(store):
    a,b = str(uuid4()), str(uuid4())
    project = store.create_resource(a, 'project', {'name':'تهران'})
    assert store.list_resources(b,'project') == []
    with pytest.raises(NotFound): store.resource(b, project['id'])
    assert store.resource(a,project['id'])['data']['name'] == 'تهران'
    store.delete_resource(a, project['id'])
    with pytest.raises(NotFound): store.resource(a,project['id'])

def test_idempotent_submit_and_exclusive_claim(store):
    owner = str(uuid4())
    project = store.create_resource(owner,'project',{'name':'one'})
    body = dict(project_id=project['id'],dataset_ids=[],query='test',idempotency_key='same')
    with ThreadPoolExecutor(4) as pool:
        results = list(pool.map(lambda _:store.submit(owner,body),range(4)))
    assert len({r['id'] for r in results}) == 1
    with pytest.raises(Conflict): store.submit(owner,body | {'query':'changed'})
    with pytest.raises(NotFound): store.job(str(uuid4()),results[0]['id'])
    with ThreadPoolExecutor(4) as pool:
        claimed = list(pool.map(lambda _:store.claim(), range(4)))
    assert sum(x is not None and x['id']==results[0]['id'] for x in claimed)==1

def test_tokens_revoke_and_accounts_disable(store):
    owner = str(uuid4())
    key, info = store.issue_token(owner,'desktop',['projects:read'],30,'test-pepper')
    assert store.token_owner(key,'test-pepper') == (owner, frozenset({'projects:read'}))
    assert 'digest' not in info
    store.revoke_token(owner,info['id'])
    assert store.token_owner(key,'test-pepper') is None
    store.disable(owner)
    assert store.is_disabled(owner)

def test_upload_reservations_cannot_oversubscribe(store):
    owner = str(uuid4())
    store.reserve(owner, 100, limit=150)
    with pytest.raises(QuotaExceeded): store.reserve(owner, 100, limit=150)
