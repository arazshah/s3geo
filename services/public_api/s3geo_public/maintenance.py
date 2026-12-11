"""Conservative retention cleanup. Dry-run is default; never scans outside registered tenant paths."""
import argparse
import json
import shutil
from pathlib import Path
from uuid import UUID
from s3geo_public.settings import Settings
from s3geo_public.store import Store
from s3geo_public.storage import StorageService

def purge(store,root,apply=False,settings=None):
    from s3geo_public.admin_settings import effective_section
    retention=effective_section(store,'storage')['retention_days']
    report=[];base=Path(root).resolve()/'tenants'
    with store.connection() as c:
        resources=c.execute("SELECT id,owner_id,kind,data FROM resources WHERE deleted_at<now()-make_interval(days=>%s)",(retention,)).fetchall()
        for row in resources:
            if row['kind']!='dataset':continue
            tenant=base/str(row['owner_id'])
            info=row['data']
            if info.get('storage_profile'):
                if settings is None:continue
                report.append({'resource_id':str(row['id']),'action':'purge_dataset'})
                if apply:
                    StorageService(settings).delete(row['owner_id'],info)
                    reservation=info.get('reservation_id')
                    if reservation:c.execute("UPDATE reservations SET state='released' WHERE id=%s AND owner_id=%s",(UUID(reservation),row['owner_id']))
                    c.execute('DELETE FROM resources WHERE id=%s',(row['id'],))
                continue
            path=tenant/info['storage_key']
            if path.is_symlink() or not path.resolve().is_relative_to(tenant.resolve()):continue
            report.append({'resource_id':str(row['id']),'action':'purge_dataset'})
            if apply:
                path.unlink(missing_ok=True)
                reservation=row['data'].get('reservation_id')
                if reservation:c.execute("UPDATE reservations SET state='released' WHERE id=%s AND owner_id=%s",(UUID(reservation),row['owner_id']))
                c.execute('DELETE FROM resources WHERE id=%s',(row['id'],))
        jobs=c.execute("SELECT id,owner_id,reservation_id,result FROM jobs WHERE deleted_at<now()-make_interval(days=>%s)",(retention,)).fetchall()
        for row in jobs:
            if (row.get('result') or {}).get('_storage_incomplete'):
                report.append({'job_id':str(row['id']),'action':'manual_storage_reconciliation_required'})
                continue
            path=base/str(row['owner_id'])/'jobs'/str(row['id'])
            if path.is_symlink():continue
            report.append({'job_id':str(row['id']),'action':'purge_job'})
            if apply:
                artifacts=(row.get('result') or {}).get('artifacts',[])
                if artifacts and settings is None:continue
                for artifact in artifacts:
                    StorageService(settings).delete(row['owner_id'],artifact)
                if path.exists():shutil.rmtree(path)
                if row['reservation_id']:c.execute("UPDATE reservations SET state='released' WHERE id=%s AND owner_id=%s",(row['reservation_id'],row['owner_id']))
                c.execute('DELETE FROM jobs WHERE id=%s',(row['id'],))
        if apply:
            c.execute('DELETE FROM web_sessions WHERE expires_at<now()')
    return report

def reconcile(store,root,apply=False,settings=None):
    report=[];base=Path(root).resolve()/'tenants'
    with store.connection() as c:
        rows=c.execute("SELECT * FROM reservations WHERE state='pending' AND created_at<now()-interval '1 hour' FOR UPDATE SKIP LOCKED").fetchall()
        for row in rows:
            journal=row.get('object_metadata')
            if journal and settings is not None:
                linked=c.execute("SELECT 1 FROM resources WHERE owner_id=%s AND data->>'reservation_id'=%s LIMIT 1",(row['owner_id'],str(row['id']))).fetchone()
                job=c.execute('SELECT id,status,lease_until>now() AS active FROM jobs WHERE reservation_id=%s',(row['id'],)).fetchone()
                if job and (job['status']=='queued' or (job['status']=='running' and job['active'])):continue
                keep=bool(linked or (job and job['status']=='succeeded'))
                report.append({'reservation_id':str(row['id']),'action':'commit_existing' if keep else 'remove_orphan'})
                if apply:
                    if not keep:
                        for metadata in journal:StorageService(settings).delete(row['owner_id'],metadata)
                        if job:
                            workspace=StorageService(settings)._local(row['owner_id'],'jobs/'+str(job['id']))
                            if workspace.exists():shutil.rmtree(workspace)
                        c.execute("UPDATE jobs SET result=(coalesce(result,'{}'::jsonb)-'_storage_incomplete') || '{\"artifacts\":[]}'::jsonb,status=CASE WHEN status='running' THEN 'failed' ELSE status END,error_code=CASE WHEN status='running' THEN 'worker_lost' ELSE error_code END WHERE reservation_id=%s",(row['id'],))
                    c.execute('UPDATE reservations SET state=%s,bytes=%s WHERE id=%s',('committed' if keep else 'released',sum(int(item['size_bytes']) for item in journal) if keep else row['bytes'],row['id']))
                continue
            if not row['storage_key']:
                report.append({'reservation_id':str(row['id']),'action':'manual_storage_reconciliation_required'})
                continue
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
        try:print(json.dumps(reconcile(store,settings.runtime_dir,args.apply,settings)+purge(store,settings.runtime_dir,args.apply,settings),ensure_ascii=False),flush=True)
        except Exception:
            if not args.loop:raise
            logging.getLogger(__name__).error('Maintenance deferred; quota retained')
        if not args.loop:return
        time.sleep(3600)
if __name__=='__main__':main()
