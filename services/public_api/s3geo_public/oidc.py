import httpx
import jwt

class OIDC:
    def __init__(self,settings,keys):self.settings=settings;self.keys=keys
    @property
    def base(self):return self.settings.issuer+'/protocol/openid-connect'
    def exchange(self,**params):
        with httpx.Client(timeout=10,follow_redirects=False) as client:
            r=client.post(self.base+'/token',data=dict(client_id=self.settings.web_client_id,
                client_secret=self.settings.web_client_secret,**params))
            r.raise_for_status()
            return r.json()
    def verify_id(self,token,nonce):
        claims=jwt.decode(token,self.keys.get_signing_key_from_jwt(token).key,
            algorithms=['RS256'],issuer=self.settings.issuer,audience=self.settings.web_client_id,
            options={'require':['exp','iat','sub','iss','aud','nonce']})
        if claims['nonce']!=nonce:raise ValueError('Invalid nonce')
    def revoke(self,refresh_token):
        with httpx.Client(timeout=5,follow_redirects=False) as client:
            response=client.post(self.base+'/revoke',data={'token':refresh_token,
                'client_id':self.settings.web_client_id,'client_secret':self.settings.web_client_secret})
            response.raise_for_status()
