"""Explicit database preparation and one-time owner mapping; never signup escalation."""
import argparse
from uuid import UUID
from s3geo_public.settings import Settings
from s3geo_public.store import Store
from s3geo_public.admin_store import AdminStore

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('action',choices=['migrate','bootstrap-owner'])
    parser.add_argument('--user-id',type=UUID,help='Exact product UUID derived from the verified issuer and subject')
    args=parser.parse_args();settings=Settings();settings.require_production();store=Store(settings.database_url)
    if args.action=='migrate':store.migrate()
    else:
        if args.user_id is None:parser.error('bootstrap-owner requires --user-id')
        AdminStore(store).bootstrap_owner(args.user_id)
        print('Owner mapping created.')
if __name__=='__main__':main()
