"""Private object storage. Resource ownership must be checked before invoking this service."""
import hashlib
import json
import shutil
from pathlib import Path, PurePosixPath
from uuid import UUID, uuid4

class StorageService:
    def __init__(self, settings, client_factory=None):
        self.settings=settings
        self.client_factory=client_factory or self._client

    def _profile(self, name=None):
        if getattr(self.settings,'database_url',None) and getattr(self.settings,'session_key',None) and (name is None or name.startswith('admin-s3-v')):
            from s3geo_public.integrations import IntegrationStore
            from s3geo_public.store import Store
            revision=None
            if name is not None:
                revision=int(name.removeprefix('admin-s3-v'))
                if revision<1:raise ValueError('Invalid storage profile')
            selected,value=IntegrationStore(Store(self.settings.database_url),self.settings.session_key).read('s3',revision)
            if selected:
                return dict(value,backend='s3',profile_id='admin-s3-v'+str(selected))
            if name is not None:raise ValueError('Storage profile is unavailable')
        if name is not None and getattr(self.settings,'database_url',None) and getattr(self.settings,'session_key',None):
            from s3geo_public.integrations import IntegrationStore
            from s3geo_public.store import Store
            _,legacy=IntegrationStore(Store(self.settings.database_url),self.settings.session_key).read('legacy_s3')
            if name in legacy.get('profiles',{}):return dict(legacy['profiles'][name],backend='s3')
        current=getattr(self.settings,'storage_profile','local-v1')
        if name is None or name==current:
            return dict(backend=getattr(self.settings,'storage_backend','local'),bucket=getattr(self.settings,'s3_bucket',None),endpoint_url=getattr(self.settings,'s3_endpoint_url',None),region=getattr(self.settings,'s3_region','us-east-1'),access_key_id=getattr(self.settings,'s3_access_key_id',None),secret_access_key=getattr(self.settings,'s3_secret_access_key',None),addressing_style=getattr(self.settings,'s3_addressing_style','path'))
        if name=='local-v1':return {'backend':'local'}
        profiles=json.loads(getattr(self.settings,'storage_profiles_json','{}') or '{}')
        if name not in profiles:raise ValueError('Storage profile is unavailable')
        return profiles[name]

    @staticmethod
    def _client(profile):
        from urllib.parse import urlsplit
        endpoint=urlsplit(profile.get('endpoint_url') or '')
        if endpoint.scheme!='https' or not endpoint.hostname or endpoint.username or endpoint.password or endpoint.query or endpoint.fragment:
            raise ValueError('Storage endpoint requires a canonical HTTPS URL')
        if not profile.get('bucket') or not profile.get('access_key_id') or not profile.get('secret_access_key'):
            raise ValueError('Storage profile is incomplete')
        import boto3
        from botocore.config import Config
        return boto3.client('s3',endpoint_url=profile['endpoint_url'],region_name=profile.get('region','us-east-1'),aws_access_key_id=profile['access_key_id'],aws_secret_access_key=profile['secret_access_key'],config=Config(signature_version='s3v4',connect_timeout=5,read_timeout=20,retries={'max_attempts':2},s3={'addressing_style':profile.get('addressing_style','path')}))

    def _local(self,owner,key):
        owner=str(UUID(str(owner)))
        parts=PurePosixPath(key).parts
        if not parts or PurePosixPath(key).is_absolute() or any(p in ('..','.') for p in parts) or '\\' in key:raise ValueError('Invalid object key')
        base=Path(self.settings.runtime_dir).resolve()/'tenants'
        path=base/owner
        if base.is_symlink() or path.is_symlink():raise ValueError('Unsafe storage path')
        for part in parts:
            path=path/part
            if path.is_symlink():raise ValueError('Unsafe storage path')
        if not path.resolve().is_relative_to((base/owner).resolve()):raise ValueError('Unsafe storage path')
        return path

    def _key(self,owner,metadata):
        key=metadata['storage_key'];profile=self._profile(metadata.get('storage_profile','local-v1'))
        if profile['backend']=='s3':
            prefix='tenants/'+str(UUID(str(owner)))+'/'
            if not key.startswith(prefix) or '..' in PurePosixPath(key).parts or '\\' in key:raise ValueError('Invalid tenant object key')
        else:
            prefix='tenants/'+str(UUID(str(owner)))+'/'
            if key.startswith('tenants/'):
                if not key.startswith(prefix):raise ValueError('Invalid tenant object key')
                key=key[len(prefix):]
            self._local(owner,key)
        return profile,key

    def prepare(self,owner,local_path,category='datasets',suffix=None):
        if category not in ('datasets','jobs','previews'):raise ValueError('Invalid storage category')
        source=Path(local_path);suffix=suffix if suffix is not None else source.suffix
        if not suffix or len(suffix)>20 or any(c not in '.abcdefghijklmnopqrstuvwxyz0123456789' for c in suffix.lower()):suffix='.bin'
        relative=category+'/'+uuid4().hex+suffix
        key='tenants/'+str(UUID(str(owner)))+'/'+relative
        profile=self._profile();name=profile.get('profile_id',getattr(self.settings,'storage_profile','local-v1'))
        digest=hashlib.sha256()
        with source.open('rb') as stream:
            for block in iter(lambda:stream.read(1024*1024),b''):digest.update(block)
        metadata={'storage_key':key,'storage_profile':name,'size_bytes':source.stat().st_size,'sha256':digest.hexdigest()}
        return metadata

    def persist(self,owner,local_path,category='datasets',suffix=None,prepared=None):
        source=Path(local_path)
        metadata=prepared or self.prepare(owner,source,category,suffix)
        profile,key=self._key(owner,metadata)
        if source.stat().st_size!=metadata['size_bytes']:raise ValueError('Prepared size mismatch')
        with source.open('rb') as stream:
            if hashlib.file_digest(stream,'sha256').hexdigest()!=metadata['sha256']:raise ValueError('Prepared checksum mismatch')
        if profile['backend']=='s3':
            self.client_factory(profile).upload_file(str(source),profile['bucket'],key,ExtraArgs={'Metadata':{'sha256':metadata['sha256']}})
        else:
            relative=key.removeprefix('tenants/'+str(UUID(str(owner)))+'/')
            target=self._local(owner,relative);target.parent.mkdir(parents=True,exist_ok=True)
            with target.open('xb') as output,source.open('rb') as input:shutil.copyfileobj(input,output)
        return metadata

    def materialize(self,owner,metadata,destination):
        profile,key=self._key(owner,metadata);destination=Path(destination);destination.parent.mkdir(parents=True,exist_ok=True)
        try:
            if profile['backend']=='s3':self.client_factory(profile).download_file(profile['bucket'],key,str(destination))
            else:shutil.copyfile(self._local(owner,key),destination)
            if metadata.get('sha256'):
                with destination.open('rb') as source:digest=hashlib.file_digest(source,'sha256').hexdigest()
                if digest!=metadata['sha256']:raise ValueError('Stored object checksum mismatch')
            return destination
        except Exception:
            destination.unlink(missing_ok=True);raise

    def open_download(self,owner,metadata):
        profile,key=self._key(owner,metadata)
        if profile['backend']=='s3':stream=self.client_factory(profile).get_object(Bucket=profile['bucket'],Key=key)['Body']
        else:stream=self._local(owner,key).open('rb')
        def chunks():
            try:
                while block:=stream.read(1024*1024):yield block
            finally:stream.close()
        return chunks()

    def delete(self,owner,metadata):
        profile,key=self._key(owner,metadata)
        if profile['backend']=='s3':self.client_factory(profile).delete_object(Bucket=profile['bucket'],Key=key)
        else:self._local(owner,key).unlink(missing_ok=True)

    def test_connection(self):
        profile=self._profile()
        if profile['backend']!='s3':return {'ok':True,'backend':'local'}
        client=self.client_factory(profile);key='s3geo-connection-tests/'+uuid4().hex;payload=uuid4().bytes
        try:
            client.put_object(Bucket=profile['bucket'],Key=key,Body=payload)
            response=client.get_object(Bucket=profile['bucket'],Key=key)
            try:
                if response['Body'].read(17)!=payload:raise ValueError('Storage verification failed')
            finally:response['Body'].close()
        finally:client.delete_object(Bucket=profile['bucket'],Key=key)
        return {'ok':True,'backend':'s3'}
