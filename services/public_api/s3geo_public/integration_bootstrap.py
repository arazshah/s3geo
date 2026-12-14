"""Explicit operator import; values stay in server memory and encrypted database rows."""
import argparse
import json
import os
import stat
from uuid import UUID
from s3geo_public.integrations import IntegrationStore, S3Config
from s3geo_public.settings import Settings
from s3geo_public.store import Store


def private_file(path):
    descriptor=os.open(path,os.O_RDONLY|os.O_NOFOLLOW)
    with os.fdopen(descriptor) as source:
        info=os.fstat(source.fileno())
        if not stat.S_ISREG(info.st_mode) or info.st_mode & 0o077 or info.st_size>65536:
            raise ValueError('A regular private file with mode 0600 is required')
        value=source.read(65537).strip()
        if not value:raise ValueError('Private input file is empty')
        return value


def import_runtime(settings,store,actor):
    vault=IntegrationStore(store,settings.session_key)
    profiles=json.loads(settings.storage_profiles_json or '{}')
    if settings.storage_backend=='s3':
        profiles[settings.storage_profile]={
            'backend':'s3','endpoint_url':settings.s3_endpoint_url,'bucket':settings.s3_bucket,
            'region':settings.s3_region,'addressing_style':settings.s3_addressing_style,
            'access_key_id':settings.s3_access_key_id,'secret_access_key':settings.s3_secret_access_key}
    snapshots={name:S3Config.model_validate({k:v for k,v in profile.items() if k not in ('backend','profile_id')}).model_dump()
               for name,profile in profiles.items() if profile.get('backend')=='s3'}
    # Freeze old named destinations before selecting a new version for future files.
    if snapshots and not vault.read('legacy_s3')[0]:
        vault.write(actor,'legacy_s3',0,{'profiles':snapshots},'Operator runtime profile migration')
    if settings.storage_backend=='s3' and not vault.read('s3')[0]:
        vault.write(actor,'s3',0,snapshots[settings.storage_profile],'Operator runtime S3 import')
    if settings.llm_api_key and not vault.read('llm')[0]:
        vault.write(actor,'llm',0,{'base_url':settings.llm_base_url,'model':settings.llm_model,'api_key':settings.llm_api_key},'Operator runtime model import')


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=['import-runtime','identity-service','import-smtp','sync-smtp'])
    parser.add_argument('--actor',type=UUID,required=True,help='Existing platform owner UUID')
    parser.add_argument('--file',help='Private JSON configuration file')
    parser.add_argument('--password-file',help='Private SMTP password file')
    parser.add_argument('--expected-revision',type=int,default=0)
    args=parser.parse_args()
    try:
        settings=Settings();settings.require_production();store=Store(settings.database_url)
        vault=IntegrationStore(store,settings.session_key);actor=str(args.actor)
        if args.action=='import-runtime':import_runtime(settings,store,actor)
        elif args.action=='sync-smtp':vault.sync_smtp(actor,args.expected_revision,'Operator identity SMTP synchronization',settings)
        else:
            if not args.file:raise ValueError('Configuration file is required')
            value=json.loads(private_file(args.file))
            if args.action=='identity-service':
                if value.get('issuer')!=settings.issuer:raise ValueError('Issuer must match the runtime trust anchor')
                section='identity'
            else:
                section='smtp'
                if args.password_file:value['password']=private_file(args.password_file)
            vault.write(actor,section,args.expected_revision,value,'Explicit operator integration bootstrap')
    except Exception:
        parser.exit(1,'Integration bootstrap failed; check private input, owner, revision and server configuration.\n')
    print('Integration bootstrap completed; no secret values are displayed.')


if __name__=='__main__':main()
