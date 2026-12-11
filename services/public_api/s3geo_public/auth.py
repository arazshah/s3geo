"""Validate access tokens against a configured issuer; never trust token URLs."""
from dataclasses import dataclass
from typing import Callable
from uuid import UUID, NAMESPACE_URL, uuid5
import logging
import jwt

class AuthenticationError(ValueError):
    pass

@dataclass(frozen=True)
class Principal:
    user_id: UUID
    subject: str
    issuer: str
    scopes: frozenset[str]
    mfa_verified: bool = False

class TokenValidator:
    def __init__(self, issuer: str, audience: str, key_resolver: Callable):
        self.issuer, self.audience, self.key_resolver = issuer, audience, key_resolver

    def validate(self, token: str) -> Principal:
        try:
            header = jwt.get_unverified_header(token)
            if header.get('alg') != 'RS256' or not isinstance(header.get('kid'), str):
                raise AuthenticationError('invalid_token')
            claims = jwt.decode(token, self.key_resolver(token), algorithms=['RS256'],
                issuer=self.issuer, audience=self.audience,
                options={'require':['exp','iat','sub','iss','aud']})
            if claims.get('typ') != 'Bearer' or not isinstance(claims['sub'], str) or not claims['sub']:
                raise AuthenticationError('invalid_token')
            if claims['exp'] - claims['iat'] > 300 or not isinstance(claims.get('scope',''), str):
                raise AuthenticationError('invalid_token')
            return Principal(uuid5(NAMESPACE_URL, self.issuer+'\x00'+claims['sub']),
                claims['sub'], self.issuer, frozenset(claims.get('scope','').split()),
                isinstance(claims.get('amr'),list) and 'otp' in claims['amr'])
        except (jwt.PyJWTError, KeyError, TypeError, ValueError) as exc:
            logging.getLogger(__name__).warning('Access token rejected exception=%s',type(exc).__name__)
            raise AuthenticationError('invalid_token') from exc
