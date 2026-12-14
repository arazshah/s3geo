"""Server-only Keycloak realm SMTP synchronization against the bootstrap issuer."""
import re
from urllib.parse import urlsplit
import httpx


class KeycloakSMTP:
    def __init__(self, settings, transport=None):
        issuer=urlsplit(settings.issuer)
        match=re.fullmatch(r'(.*/)?realms/([A-Za-z0-9._-]+)',issuer.path.lstrip('/'))
        if issuer.scheme!='https' or not issuer.hostname or issuer.username or issuer.password or issuer.query or issuer.fragment or not match:
            raise ValueError('A trusted Keycloak realm issuer is required')
        self.issuer=settings.issuer
        prefix=match.group(1) or ''
        self.realm_url=f'{issuer.scheme}://{issuer.netloc}/{prefix}admin/realms/{match.group(2)}'
        self.transport=transport

    def apply(self, credentials, smtp):
        if credentials.get('issuer',self.issuer)!=self.issuer:
            raise ValueError('Identity credentials belong to a different issuer')
        if not smtp.get('starttls',True) and smtp['port']!=465:
            raise ValueError('Verified SMTP TLS is required')
        if smtp.get('username') and not smtp.get('password'):
            raise ValueError('SMTP password is required')
        config={'host':smtp['host'],'port':str(smtp['port']),'from':smtp['from_email'],
                'starttls':str(smtp['port']!=465).lower(),'ssl':str(smtp['port']==465).lower(),
                'auth':str(bool(smtp.get('username'))).lower(),'user':smtp.get('username',''),'password':smtp.get('password','')}
        with httpx.Client(timeout=15,follow_redirects=False,transport=self.transport) as client:
            response=client.post(self.issuer+'/protocol/openid-connect/token',data={
                'grant_type':'client_credentials','client_id':credentials['client_id'],'client_secret':credentials['client_secret']})
            if response.status_code!=200:raise ValueError('Identity service authentication failed')
            token=response.json()['access_token']
            response=client.put(self.realm_url,headers={'Authorization':'Bearer '+token},json={'smtpServer':config})
            if response.status_code!=204:raise ValueError('Identity SMTP update failed')
