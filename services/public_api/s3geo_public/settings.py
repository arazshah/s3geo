from pydantic import AnyHttpUrl, field_validator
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

    database_url: str | None = None
    database_password: str | None = None
    session_key: str | None = None
    token_pepper: str | None = None
    web_client_id: str = 's3geo-web'
    web_client_secret: str | None = None
    runtime_dir: str = '/app/var'
    web_origins: tuple[str,...] = ('https://s3geo.com','https://mcp.s3geo.com')

    def model_post_init(self, context):
        if not self.database_url and self.database_password:
            from psycopg.conninfo import make_conninfo
            self.database_url=make_conninfo(host='database',dbname='s3geo',user='s3geo',password=self.database_password)

    def require_production(self):
        if not self.database_url or not self.session_key or not self.web_client_secret or not self.token_pepper or len(self.token_pepper)<32:
            raise ValueError('Database, encryption key, client secret and token pepper are required')
