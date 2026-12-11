"""Explicit, copy-only migration. Unlisted legacy data is never made public."""
import argparse
import hashlib
import json
from pathlib import Path
from uuid import UUID,uuid5,NAMESPACE_URL
from psycopg.types.json import Jsonb
from s3geo_public.store import Store,Conflict
from s3geo_public.settings import Settings

def import_manifest(store,source_root,runtime_root,manifest,apply=False):
    source=Path(source_root).resolve();runtime=Path(runtime_root).resolve()
    if runtime==source or runtime.is_relative_to(source):raise ValueError('Separate destination required')
    prepared=[]
    for project in manifest['projects']:
        owner=str(UUID(project['owner_id']))
        pid=uuid5(NAMESPACE_URL,'s3geo:legacy:'+owner+':'+project['legacy_id'])
        datasets=[]
        for entry in project.get('datasets',[]):
            original=source/entry['relative_path'];path=original.resolve()
            if original.is_symlink() or not path.is_relative_to(source) or not path.is_file() or path.suffix not in ('.json','.geojson'):raise ValueError('Invalid source path')
            if path.stat().st_size>100*1024*1024:raise ValueError('Legacy file exceeds supported limit')
            content=path.read_bytes();data=json.loads(content)
            if not isinstance(data,dict) or data.get('type')!='FeatureCollection' or not isinstance(data.get('features'),list):raise ValueError('Only GeoJSON FeatureCollection is supported')
            digest=hashlib.sha256(content).hexdigest();id=uuid5(pid,entry['relative_path'])
            datasets.append((id,content,{'name':entry.get('name',path.name),'storage_key':'datasets/'+str(id)+'.geojson',
                'size_bytes':len(content),'feature_count':len(data['features']),'crs':'EPSG:4326','legacy_sha256':digest}))
        prepared.append((owner,pid,project,datasets))
    report=[{'owner_id':owner,'project_id':str(pid),'dataset_count':len(datasets)} for owner,pid,_,datasets in prepared]
    if not apply:return report
    for owner,pid,project,datasets in prepared:
        with store.connection() as c:
            store.lock_owner(c,owner)
            existing=c.execute('SELECT owner_id,kind FROM resources WHERE id=%s',(pid,)).fetchone()
            if existing and (str(existing['owner_id'])!=owner or existing['kind']!='project'):raise Conflict()
            c.execute("INSERT INTO resources(id,owner_id,kind,data) VALUES (%s,%s,'project',%s) ON CONFLICT DO NOTHING",(pid,owner,Jsonb({'name':project['name']})))
        for id,content,data in datasets:
            with store.connection() as c:
                existing=c.execute('SELECT owner_id,data FROM resources WHERE id=%s',(id,)).fetchone()
                if existing:
                    if str(existing['owner_id'])!=owner or existing['data'].get('legacy_sha256')!=data['legacy_sha256']:raise Conflict()
                    continue
            tenant=runtime/'tenants'/owner;path=tenant/data['storage_key'];path.parent.mkdir(parents=True,exist_ok=True)
            if path.is_symlink() or not path.resolve().is_relative_to(tenant.resolve()):raise ValueError('Invalid destination')
            reservation=store.reserve(owner,len(content),storage_key=data['storage_key']);tmp=path.with_suffix('.tmp')
            try:
                if path.exists():raise Conflict()
                with tmp.open('xb') as f:f.write(content)
                tmp.replace(path)
                data['reservation_id']=str(reservation)
                with store.connection() as c:
                    store.lock_owner(c,owner)
                    c.execute("INSERT INTO resources(id,owner_id,kind,project_id,data) VALUES (%s,%s,'dataset',%s,%s)",(id,owner,pid,Jsonb(data)))
                    c.execute("UPDATE reservations SET state='committed' WHERE id=%s",(reservation,))
            except Exception:
                tmp.unlink(missing_ok=True)
                # Preserve quota on cleanup uncertainty; never delete a preexisting destination.
                raise
    return report

def main():
    parser=argparse.ArgumentParser();parser.add_argument('--source-root',required=True);parser.add_argument('--manifest',required=True);parser.add_argument('--apply',action='store_true');args=parser.parse_args()
    settings=Settings();settings.require_production()
    print(json.dumps(import_manifest(Store(settings.database_url),args.source_root,settings.runtime_dir,json.loads(Path(args.manifest).read_text()),args.apply),ensure_ascii=False))
if __name__=='__main__':main()
