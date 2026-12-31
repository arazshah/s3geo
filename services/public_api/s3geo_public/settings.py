from typing import Literal
from pydantic import AnyHttpUrl, Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix='S3GEO_', extra='ignore')
    issuer: str
    audience: str

    @field_validator('issuer', 'audience')
    @classmethod
    def secure_url(cls, value: str) -> str:
        parsed = AnyHttpUrl(value)
        if parsed.scheme != 'https' or parsed.username or parsed.password or parsed.query or parsed.fragment:
            raise ValueError('A public HTTPS URL without credentials, query or fragment is required')
        if value.endswith('/'):
            raise ValueError('Canonical URLs must not end with a slash')
        return value

    database_url: str | None = Field(default=None,repr=False)
    database_password: str | None = Field(default=None,repr=False)
    session_key: str | None = Field(default=None,repr=False)
    token_pepper: str | None = Field(default=None,repr=False)
    web_client_id: str = 's3geo-web'
    web_client_secret: str | None = Field(default=None,repr=False)
    runtime_dir: str = '/app/var'
    web_origins: tuple[str,...] = ('https://s3geo.com','https://mcp.s3geo.com','https://live.s3geo.com')
    admin_require_mfa: bool = True
    storage_backend: Literal['local','s3'] = 'local'
    storage_profile: str = 'local-v1'
    storage_profiles_json: str = Field(default='{}',repr=False)
    s3_endpoint_url: str | None = None
    s3_bucket: str | None = None
    s3_region: str = 'us-east-1'
    s3_access_key_id: str | None = Field(default=None,repr=False)
    s3_secret_access_key: str | None = Field(default=None,repr=False)
    s3_addressing_style: Literal['path','virtual'] = 'path'
    llm_api_key: str | None = Field(default=None,repr=False)
    llm_base_url: str = 'https://api.openai.com/v1'
    llm_model: str = 'gpt-4o-mini'
    workbench_artifact_dir: str | None = None
    workbench_wait_seconds: int = Field(default=25, ge=0, le=25)
    core_version: str = '0.10.2'

    @model_validator(mode='after')
    def storage_configuration(self):
        if self.storage_backend=='s3':
            if not all((self.s3_endpoint_url,self.s3_bucket,self.s3_access_key_id,self.s3_secret_access_key)):
                raise ValueError('S3 requires endpoint, bucket and server credentials')
            url=AnyHttpUrl(self.s3_endpoint_url)
            if url.scheme!='https' or url.username or url.password or url.query or url.fragment:
                raise ValueError('S3 endpoint must use HTTPS without embedded credentials')
            if self.storage_profile=='local-v1':
                raise ValueError('Use a distinct storage profile identifier for S3')
        url=AnyHttpUrl(self.llm_base_url)
        if url.scheme!='https' or url.username or url.password:
            raise ValueError('LLM provider requires a credential-free HTTPS endpoint')
        return self

    def model_post_init(self, context):
        if not self.database_url and self.database_password:
            from psycopg.conninfo import make_conninfo
            self.database_url=make_conninfo(host='database',dbname='s3geo',user='s3geo',password=self.database_password)

    def require_production(self):
        if not self.database_url or not self.session_key or not self.web_client_secret or not self.token_pepper or len(self.token_pepper)<32:
            raise ValueError('Database, encryption key, client secret and token pepper are required')
