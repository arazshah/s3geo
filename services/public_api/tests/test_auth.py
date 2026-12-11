import time
import uuid
import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from s3geo_public.auth import TokenValidator, AuthenticationError

ISSUER = 'https://auth.s3geo.com/realms/s3geo'
AUDIENCE = 'https://mcp.s3geo.com/mcp'

@pytest.fixture
def keys():
    return rsa.generate_private_key(public_exponent=65537, key_size=2048)

def token(keys, **overrides):
    claims = dict(iss=ISSUER, aud=AUDIENCE, sub='alice', exp=int(time.time())+60,
                  iat=int(time.time()), typ='Bearer', scope='projects:read')
    claims.update(overrides)
    return jwt.encode(claims, keys, algorithm='RS256', headers={'kid':'test'})

def test_valid_identity_is_issuer_bound(keys):
    validator = TokenValidator(ISSUER, AUDIENCE, lambda _: keys.public_key())
    p = validator.validate(token(keys))
    assert p.user_id == uuid.uuid5(uuid.NAMESPACE_URL, ISSUER+'\x00alice')
    assert p.scopes == frozenset({'projects:read'})

def test_mfa_assurance_comes_only_from_verified_amr(keys):
    validator = TokenValidator(ISSUER, AUDIENCE, lambda _: keys.public_key())
    assert validator.validate(token(keys,amr=['pwd','otp'])).mfa_verified is True
    assert validator.validate(token(keys,amr='otp')).mfa_verified is False
    assert validator.validate(token(keys,acr='2')).mfa_verified is False

@pytest.mark.parametrize('bad', [dict(iss='https://evil.example'),dict(aud='wrong'),
    dict(exp=1),dict(typ='ID'),dict(sub=''),dict(scope=['admin']),dict(iat=1)])
def test_invalid_token_rejected(keys, bad):
    validator = TokenValidator(ISSUER, AUDIENCE, lambda _: keys.public_key())
    with pytest.raises(AuthenticationError):
        validator.validate(token(keys, **bad))

def test_wrong_signature_and_unsigned_rejected(keys):
    other = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    validator = TokenValidator(ISSUER, AUDIENCE, lambda _: other.public_key())
    with pytest.raises(AuthenticationError):
        validator.validate(token(keys))
    with pytest.raises(AuthenticationError):
        validator.validate(jwt.encode({'sub':'alice'}, key='', algorithm='none'))
