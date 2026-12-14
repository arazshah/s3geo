from types import SimpleNamespace
import httpx
import pytest


def test_keycloak_sync_targets_only_trusted_realm_and_preserves_other_settings():
    from s3geo_public.identity_integration import KeycloakSMTP
    calls=[]
    def respond(request):
        calls.append(request)
        if request.url.path.endswith('/token'):
            assert b'grant_type=client_credentials' in request.content
            return httpx.Response(200,json={'access_token':'fixture-token'})
        if request.method=='GET':return httpx.Response(200,json={'realm':'product','smtpServer':{'host':'old'},'verifyEmail':True})
        assert request.method=='PUT'
        import json
        body=json.loads(request.content)
        assert set(body)=={'smtpServer'}
        assert body['smtpServer']['starttls']=='true'
        assert body['smtpServer']['password']=='fixture-password'
        return httpx.Response(204)
    settings=SimpleNamespace(issuer='https://identity.example/realms/product')
    KeycloakSMTP(settings,transport=httpx.MockTransport(respond)).apply({'client_id':'smtp-admin','client_secret':'fixture-secret'}, {'host':'mail.example','port':587,'starttls':True,'username':'mail','password':'fixture-password','from_email':'mail@example.com'})
    assert [r.url.path for r in calls]==['/realms/product/protocol/openid-connect/token','/admin/realms/product']


def test_identity_redirect_cannot_receive_service_credentials():
    from s3geo_public.identity_integration import KeycloakSMTP
    calls=[]
    def respond(request):
        calls.append(request)
        return httpx.Response(307,headers={'Location':'https://attacker.example/token'})
    with pytest.raises(Exception):
        KeycloakSMTP(SimpleNamespace(issuer='https://identity.example/realms/product'),transport=httpx.MockTransport(respond)).apply({'client_id':'id','client_secret':'secret'}, {'host':'mail','port':587,'starttls':True,'password':'secret','from_email':'x@y.z'})
    assert len(calls)==1


def test_plaintext_smtp_is_rejected_before_credentials_are_sent():
    from s3geo_public.identity_integration import KeycloakSMTP
    with pytest.raises(ValueError):
        KeycloakSMTP(SimpleNamespace(issuer='https://identity.example/realms/product')).apply({'client_id':'id','client_secret':'secret'}, {'host':'mail','port':25,'starttls':False,'from_email':'x@y.z'})


def test_bootstrap_private_input_rejects_empty_or_shared_files(tmp_path):
    from s3geo_public.integration_bootstrap import private_file
    path=tmp_path/'private.json';path.write_text('');path.chmod(0o600)
    with pytest.raises(ValueError):private_file(path)
    path.write_text('fixture-secret');path.chmod(0o644)
    with pytest.raises(ValueError):private_file(path)
    path.chmod(0o600)
    assert private_file(path)=='fixture-secret'
    link=tmp_path/'link';link.symlink_to(path)
    with pytest.raises(OSError):private_file(link)
