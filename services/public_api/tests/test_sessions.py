import os
import pytest
from cryptography.fernet import Fernet
from s3geo_public.sessions import Sessions, safe_return_path
from s3geo_public.store import Store
from uuid import uuid4

@pytest.fixture
def sessions():
    url=os.environ.get('S3GEO_TEST_DATABASE_URL')
    if not url: pytest.skip('isolated PostgreSQL required')
    store=Store(url);store.migrate()
    return Sessions(store,Fernet.generate_key().decode())

def test_encrypted_session_expiry_and_revoke(sessions):
    owner=str(uuid4())
    cookie=sessions.create({'access_token':'never-store-plaintext','csrf':'csrf'},owner,60)
    assert sessions.read(cookie)['access_token']=='never-store-plaintext'
    with sessions.store.connection() as c:
        raw=c.execute('SELECT value FROM web_sessions WHERE digest=%s',(sessions.digest(cookie),)).fetchone()['value']
        assert 'never-store-plaintext' not in raw
    sessions.revoke(cookie)
    assert sessions.read(cookie) is None
    expired=sessions.create({'test':1},owner,-1)
    assert sessions.read(expired) is None

@pytest.mark.parametrize('path',['https://evil.example','//evil.example','/\\evil','/api/v1/auth/callback','/a\r\nb'])
def test_open_redirect_rejected(path):
    assert safe_return_path(path)=='/account'

def test_rotated_encryption_key_invalidates_session_cleanly(sessions):
    owner=str(uuid4());cookie=sessions.create({'tokens':{'access_token':'old'}},owner)
    rotated=Sessions(sessions.store,Fernet.generate_key().decode())
    assert rotated.read(cookie) is None
    assert rotated.refreshed(cookie,lambda value:value) is None
