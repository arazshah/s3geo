"""Owner-managed encrypted integration documents; secret values are write-only."""
import base64
import json
from cryptography.fernet import Fernet
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.hkdf import HKDF
from pydantic import BaseModel, ConfigDict, Field, field_validator
from s3geo_public.admin_store import AdminStore
from s3geo_public.store import Conflict

class Config(BaseModel):
    model_config=ConfigDict(extra='forbid',strict=True)
class LLMConfig(Config):
    base_url:str=Field(max_length=500)
    model:str=Field(min_length=1,max_length=100)
    api_key:str=Field(default='',max_length=8192,repr=False)
    @field_validator('base_url')
    @classmethod
    def endpoint(cls,value):
        from urllib.parse import urlsplit
        p=urlsplit(value)
        if p.scheme!='https' or not p.hostname or p.username or p.password or p.query or p.fragment:raise ValueError('Canonical HTTPS endpoint required')
        return value.rstrip('/')
class SMTPConfig(Config):
    host:str=Field(min_length=1,max_length=253,pattern=r'^[A-Za-z0-9][A-Za-z0-9.-]*$')
    port:int=Field(default=587,ge=1,le=65535)
    starttls:bool=True
    username:str=Field(default='',max_length=500)
    password:str=Field(default='',max_length=8192,repr=False)
    from_email:str=Field(min_length=3,max_length=254,pattern=r'^[^\s@<>\r\n]+@[^\s@<>\r\n]+$')
class S3Config(Config):
    endpoint_url:str=Field(max_length=500)
    bucket:str=Field(min_length=1,max_length=253,pattern=r'^[A-Za-z0-9][A-Za-z0-9.-]*$')
    region:str=Field(default='us-east-1',min_length=1,max_length=100)
    addressing_style:str=Field(default='path',pattern=r'^(path|virtual)$')
    access_key_id:str=Field(default='',max_length=8192,repr=False)
    secret_access_key:str=Field(default='',max_length=8192,repr=False)
    @field_validator('endpoint_url')
    @classmethod
    def endpoint(cls,value):return LLMConfig.endpoint(value)
class IdentityConfig(Config):
    issuer:str
    client_id:str=Field(min_length=1,max_length=253)
    client_secret:str=Field(min_length=1,max_length=8192,repr=False)
class LegacyS3Config(Config):
    profiles:dict[str,S3Config]
PUBLIC_SECTIONS=('llm','smtp','s3')
SCHEMAS={'llm':LLMConfig,'smtp':SMTPConfig,'s3':S3Config,'identity':IdentityConfig,'legacy_s3':LegacyS3Config}
SECRET_FIELDS={'llm':{'api_key'},'smtp':{'password'},'s3':{'access_key_id','secret_access_key'},'identity':{'client_secret'},'legacy_s3':{'profiles'}}

class IntegrationStore:
    def __init__(self,store,master_key):
        if not master_key:raise ValueError('Encryption root is required')
        raw=base64.urlsafe_b64decode(master_key)
        key=HKDF(algorithm=hashes.SHA256(),length=32,salt=None,info=b's3geo/integrations/v1').derive(raw)
        self.cipher=Fernet(base64.urlsafe_b64encode(key));self.store=store;self.admin=AdminStore(store)
    def _decode(self,ciphertext,section):
        payload=json.loads(self.cipher.decrypt(ciphertext.encode()))
        if payload['section']!=section:raise ValueError('Invalid encrypted integration context')
        return payload['value']
    def read(self,section,revision=None):
        if section not in SCHEMAS:raise ValueError('Unknown integration')
        with self.store.connection() as c:
            row=c.execute('SELECT revision,ciphertext FROM integration_settings WHERE section=%s AND (%s::bigint IS NULL OR revision=%s) ORDER BY revision DESC LIMIT 1',(section,revision,revision)).fetchone()
        return (row['revision'],self._decode(row['ciphertext'],section)) if row else (0,{})
    @staticmethod
    def public(section,revision,value):
        return {'section':section,'revision':revision,'value':{k:v for k,v in value.items() if k not in SECRET_FIELDS[section]},
                'configured_secrets':sorted(k for k in SECRET_FIELDS[section] if value.get(k)),
                'status':'saved_not_tested' if revision else 'not_configured'}
    def list(self):
        rows=[self.public(s,*self.read(s)) for s in PUBLIC_SECTIONS]
        smtp=next(row for row in rows if row['section']=='smtp')
        if smtp['revision']:
            with self.store.connection() as c:
                synced=c.execute("SELECT 1 FROM admin_audit WHERE action='integration_identity_sync' AND target='smtp' AND revision=%s AND outcome='success' LIMIT 1",(smtp['revision'],)).fetchone()
            if synced:smtp['status']='identity_smtp_synchronized_delivery_not_tested'
        return rows
    def write(self,actor,section,expected_revision,value,reason):
        if section not in SCHEMAS:raise ValueError('Unknown integration')
        # Validate before retaining previous secrets. Empty/omitted secret means keep.
        validated=SCHEMAS[section].model_validate(value).model_dump()
        with self.store.connection() as c:
            self.admin.lock(c);self.admin.authorize(c,actor,('owner',))
            previous=c.execute('SELECT revision,ciphertext FROM integration_settings WHERE section=%s ORDER BY revision DESC LIMIT 1',(section,)).fetchone()
            revision=previous['revision'] if previous else 0
            if revision!=expected_revision:raise Conflict('Integration revision changed')
            old=self._decode(previous['ciphertext'],section) if previous else {}
            if section=='llm' and old.get('api_key') and validated['base_url']!=old.get('base_url') and not validated.get('api_key'):
                raise ValueError('A changed provider endpoint requires an explicit new key')
            if section=='s3' and old.get('secret_access_key') and validated['endpoint_url']!=old.get('endpoint_url') and not all(validated.get(k) for k in SECRET_FIELDS[section]):
                raise ValueError('A changed S3 endpoint requires explicit credentials')
            if section=='smtp' and old.get('password') and any(validated.get(k)!=old.get(k) for k in ('host','port','username','starttls')) and not validated.get('password'):
                raise ValueError('A changed SMTP destination requires an explicit new password')
            for key in SECRET_FIELDS[section]:
                if not validated.get(key):validated[key]=old.get(key,'')
            revision+=1
            ciphertext=self.cipher.encrypt(json.dumps({'section':section,'value':validated}).encode()).decode()
            c.execute('INSERT INTO integration_settings(section,revision,ciphertext,actor_id) VALUES (%s,%s,%s,%s)',(section,revision,ciphertext,actor))
            self.admin.audit(c,actor,'integration_saved',section,reason,revision,{'changed_fields':sorted(value)})
        return self.public(section,revision,validated)

    def sync_smtp(self,actor,expected_revision,reason,settings):
        from s3geo_public.identity_integration import KeycloakSMTP
        # Keep role checks, latest revision and outbound update serialized with edits.
        with self.store.connection() as c:
            self.admin.lock(c);self.admin.authorize(c,actor,('owner',))
            row=c.execute("SELECT revision,ciphertext FROM integration_settings WHERE section='smtp' ORDER BY revision DESC LIMIT 1").fetchone()
            if not row or row['revision']!=expected_revision:raise Conflict('SMTP revision changed')
            smtp=self._decode(row['ciphertext'],'smtp')
            _,credentials=self.read('identity')
            if not credentials:raise ValueError('Identity service bootstrap is required')
            KeycloakSMTP(settings).apply(credentials,smtp)
            self.admin.audit(c,actor,'integration_identity_sync','smtp',reason,expected_revision)
        return {'ok':True,'revision':expected_revision,'status':'identity_smtp_synchronized_delivery_not_tested','identity_email_ready':True}
