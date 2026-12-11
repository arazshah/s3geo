import pytest
from pydantic import ValidationError
from s3geo_public.settings import Settings

BASE = dict(issuer='https://auth.s3geo.com/realms/s3geo', audience='https://mcp.s3geo.com/mcp')


def test_live_origin_and_admin_mfa_are_secure_defaults():
    settings = Settings(**BASE)
    assert 'https://live.s3geo.com' in settings.web_origins
    assert settings.admin_require_mfa is True
    assert settings.storage_backend == 'local'


def test_s3_requires_complete_https_config():
    with pytest.raises(ValidationError):
        Settings(**BASE, storage_backend='s3', s3_endpoint_url='http://example.com')
    with pytest.raises(ValidationError):
        Settings(**BASE, storage_backend='s3', s3_endpoint_url='https://example.com')


def test_secrets_are_excluded_from_repr():
    settings = Settings(**BASE, llm_api_key='do-not-print', s3_secret_access_key='hidden-value')
    assert 'do-not-print' not in repr(settings)
    assert 'hidden-value' not in repr(settings)
