from types import SimpleNamespace
from uuid import uuid4
import pytest
from s3geo_public.storage import StorageService

def settings(tmp_path, **kwargs):
    return SimpleNamespace(runtime_dir=str(tmp_path),storage_backend='local',storage_profile='local-v1',**kwargs)

def test_local_storage_roundtrip_and_tenant_boundary(tmp_path):
    service=StorageService(settings(tmp_path));owner=str(uuid4());source=tmp_path/'input';source.write_bytes(b'hello')
    info=service.persist(owner,source,suffix='.json')
    out=tmp_path/'out';service.materialize(owner,info,out);assert out.read_bytes()==b'hello'
    with pytest.raises(ValueError):service.materialize(str(uuid4()),info,tmp_path/'stolen')
    with pytest.raises(ValueError):service.materialize(owner,{'storage_key':'../input'},tmp_path/'stolen')

def test_local_storage_rejects_parent_symlink(tmp_path):
    owner=str(uuid4());tenant=tmp_path/'tenants'/owner;tenant.mkdir(parents=True)
    elsewhere=tmp_path/'elsewhere';elsewhere.mkdir();(elsewhere/'secret').write_text('secret');(tenant/'datasets').symlink_to(elsewhere)
    service=StorageService(settings(tmp_path))
    with pytest.raises(ValueError):service.materialize(owner,{'storage_key':'datasets/secret'},tmp_path/'out')

def test_s3_failure_does_not_report_persisted_object(tmp_path):
    class Broken:
        def upload_file(self,*args,**kwargs):raise OSError('secret endpoint')
    s=settings(tmp_path);s.storage_backend='s3';s.storage_profile='s3-one';s.s3_bucket='bucket';s.s3_endpoint_url='https://s3.example.com';s.s3_access_key_id='key';s.s3_secret_access_key='secret';s.s3_region='us-east-1';s.s3_addressing_style='path'
    service=StorageService(s,client_factory=lambda profile:Broken());source=tmp_path/'input';source.write_bytes(b'data')
    with pytest.raises(OSError):service.persist(str(uuid4()),source)

def test_s3_connection_test_verifies_and_deletes_private_generated_key(tmp_path):
    import io
    calls=[]
    class Fake:
        def put_object(self,**kwargs):
            calls.append(('put',kwargs));self.payload=kwargs['Body']
        def get_object(self,**kwargs):
            calls.append(('get',kwargs));return {'Body':io.BytesIO(self.payload)}
        def delete_object(self,**kwargs):calls.append(('delete',kwargs))
    s=settings(tmp_path);s.storage_backend='s3';s.s3_bucket='bucket';fake=Fake()
    result=StorageService(s,lambda profile:fake).test_connection()
    assert result=={'ok':True,'backend':'s3'}
    assert [c[0] for c in calls]==['put','get','delete']
    assert calls[0][1]['Key'].startswith('s3geo-connection-tests/')
    assert 'ACL' not in calls[0][1]

def test_s3_cross_tenant_key_rejected_before_network(tmp_path):
    s=settings(tmp_path);s.storage_backend='s3';s.storage_profile='s3-one';s.s3_bucket='bucket'
    service=StorageService(s,lambda profile:pytest.fail('network must not be called'))
    with pytest.raises(ValueError):service.open_download(str(uuid4()),{'storage_profile':'s3-one','storage_key':'tenants/'+str(uuid4())+'/datasets/file'})

def test_old_s3_profile_requires_https_before_sdk_request(tmp_path):
    with pytest.raises(ValueError):
        StorageService._client({'endpoint_url':'http://unsafe.internal','bucket':'bucket','access_key_id':'key','secret_access_key':'secret'})

def test_prepare_identifies_exact_failed_transfer_key(tmp_path):
    captured=[]
    class Failed:
        def upload_file(self,path,bucket,key,**kwargs):captured.append(key);raise OSError('interrupted')
    s=settings(tmp_path);s.storage_backend='s3';s.storage_profile='s3-one';s.s3_bucket='bucket'
    service=StorageService(s,lambda profile:Failed());owner=str(uuid4());path=tmp_path/'input';path.write_bytes(b'data')
    metadata=service.prepare(owner,path)
    with pytest.raises(OSError):service.persist(owner,path,prepared=metadata)
    assert captured==[metadata['storage_key']]
