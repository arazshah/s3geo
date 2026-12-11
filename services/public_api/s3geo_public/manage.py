"""Explicit database preparation; never silently migrate on web startup."""
import argparse
from s3geo_public.settings import Settings
from s3geo_public.store import Store

def main():
    parser=argparse.ArgumentParser();parser.add_argument('action',choices=['migrate']);args=parser.parse_args()
    settings=Settings();settings.require_production()
    if args.action=='migrate':Store(settings.database_url).migrate()
if __name__=='__main__':main()
