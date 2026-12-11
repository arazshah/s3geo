"""Conservative retention cleanup. Dry-run is default; never scans outside registered tenant paths."""
import argparse
import json
import shutil
from pathlib import Path
from uuid import UUID
from s3geo_public.settings import Settings
from s3geo_public.store import Store

def purge(store,root,apply=False):
    report=[];base=Path(root).resolve()/'tenants'
    with store.connection() as c:
        resources=c.execute("SELECT id,owner_id,kind,data FROM resources WHERE deleted_at<now()-interval '30 days'").fetchall()
        for row in resources:
            if row['kind']!='dataset':continue
            tenant=base/str(row['owner_id']);path=(tenant/row['data']['storage_key'])
            if path.is_symlink() or not path.resolve().is_relative_to(tenant.resolve()):continue
            report.append({'resource_id':str(row['id']),'action':'purge_dataset'})
            if apply:
                path.unlink(missing_ok=True)
                reservation=row['data'].get('reservation_id')
                if reservation:c.execute("UPDATE reservations SET state='released' WHERE id=%s AND owner_id=%s",(UUID(reservation),row['owner_id']))
                c.execute('DELETE FROM resources WHERE id=%s',(row['id'],))
        jobs=c.execute("SELECT id,owner_id,reservation_id FROM jobs WHERE deleted_at<now()-interval '30 days'").fetchall()
        for row in jobs:
            path=base/str(row['owner_id'])/'jobs'/str(row['id'])
            if path.is_symlink():continue
            report.append({'job_id':str(row['id']),'action':'purge_job'})
            if apply:
                if path.exists():shutil.rmtree(path)
                if row['reservation_id']:c.execute("UPDATE reservations SET state='released' WHERE id=%s AND owner_id=%s",(row['reservation_id'],row['owner_id']))
                c.execute('DELETE FROM jobs WHERE id=%s',(row['id'],))
        if apply:
            c.execute('DELETE FROM web_sessions WHERE expires_at<now()')
    return report

def reconcile(store,root,apply=False):
    report=[];base=Path(root).resolve()/'tenants'
    with store.connection() as c:
        rows=c.execute("SELECT * FROM reservations WHERE state='pending' AND created_at<now()-interval '1 hour' FOR UPDATE SKIP LOCKED").fetchall()
        for row in rows:
            if not row['storage_key']:continue # Old untracked allocation requires manual inventory.
            tenant=base/str(row['owner_id']);path=tenant/row['storage_key']
            if path.is_symlink() or not path.resolve().is_relative_to(tenant.resolve()):continue
            linked=c.execute("SELECT 1 FROM resources WHERE owner_id=%s AND data->>'reservation_id'=%s LIMIT 1",(row['owner_id'],str(row['id']))).fetchone()
            job=c.execute('SELECT status FROM jobs WHERE reservation_id=%s',(row['id'],)).fetchone()
            if job and job['status']=='running':
                active=c.execute("SELECT 1 FROM jobs WHERE reservation_id=%s AND lease_until>now()",(row['id'],)).fetchone()
                if active:continue
                if apply:c.execute("UPDATE jobs SET status='failed',error_code='worker_lost',updated_at=now() WHERE reservation_id=%s",(row['id'],))
            keep=bool(linked or (job and job['status']=='succeeded'))
            report.append({'reservation_id':str(row['id']),'action':'commit_existing' if keep else 'remove_orphan'})
            if not apply:continue
            if keep:
                size=sum(p.stat().st_size for p in path.rglob('*') if p.is_file()) if path.is_dir() else path.stat().st_size if path.exists() else row['bytes']
                c.execute("UPDATE reservations SET state='committed',bytes=%s WHERE id=%s",(size,row['id']))
            else:
                if path.is_dir():shutil.rmtree(path)
                else:path.unlink(missing_ok=True)
                c.execute("UPDATE reservations SET state='released' WHERE id=%s",(row['id'],))
    return report

def main():
    import time,logging
    parser=argparse.ArgumentParser();parser.add_argument('--apply',action='store_true');parser.add_argument('--loop',action='store_true');args=parser.parse_args()
    settings=Settings();settings.require_production();store=Store(settings.database_url)
    while True:
        try:print(json.dumps(reconcile(store,settings.runtime_dir,args.apply)+purge(store,settings.runtime_dir,args.apply),ensure_ascii=False),flush=True)
        except Exception:
            if not args.loop:raise
            logging.getLogger(__name__).error('Maintenance deferred; quota retained')
        if not args.loop:return
        time.sleep(3600)
if __name__=='__main__':main()
