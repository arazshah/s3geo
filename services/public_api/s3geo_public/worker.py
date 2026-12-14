"""One bounded subprocess per analysis; transport lifetime does not own execution."""
import json
import multiprocessing
import os
import signal
import time
from pathlib import Path
from s3geo_public.core_adapter import execute

def write_artifacts(result,root):
    import csv,html
    root=Path(root);root.mkdir(parents=True,exist_ok=True)
    raster_files=[]
    output=result.get('output')
    if isinstance(output,dict) and 'data' in output and isinstance(output.get('metadata'),dict):
        metadata=output['metadata']
        if metadata.get('crs') and metadata.get('transform'):
            import numpy as np,rasterio
            from rasterio.transform import Affine
            from rasterio.warp import transform_bounds
            from s3geo_public.dataset_formats import raster_preview
            array=np.asarray(output['data'],dtype='float32')
            if array.ndim==2:array=array[None,:,:]
            if array.ndim!=3 or array.size>2_000_000:raise ValueError('Raster output exceeds export limits')
            transform=Affine(*metadata['transform'][:6])
            with rasterio.open(root/'output.tif','w',driver='GTiff',height=array.shape[1],width=array.shape[2],
                               count=array.shape[0],dtype='float32',crs=metadata['crs'],transform=transform,nodata=float('nan')) as target:
                target.write(array)
                result['raster_bounds']=list(transform_bounds(target.crs,'EPSG:4326',*target.bounds,densify_pts=21))
            (root/'preview.png').write_bytes(raster_preview(root/'output.tif'))
            raster_files=['output.tif','preview.png']
    (root/'result.json').write_text(json.dumps(result,ensure_ascii=False,allow_nan=False),encoding='utf-8')
    files=['result.json']+raster_files
    geojson=result.get('geojson')
    if isinstance(geojson,dict) and geojson.get('type')=='FeatureCollection':
        (root/'output.geojson').write_text(json.dumps(geojson,ensure_ascii=False,allow_nan=False),encoding='utf-8')
        features=geojson.get('features',[])
        fields=sorted({str(k) for feature in features for k in (feature.get('properties') or {})})
        with (root/'table.csv').open('w',newline='',encoding='utf-8') as stream:
            writer=csv.writer(stream)
            def cell(value):
                value=str(value) if value is not None else ''
                return "'"+value if value.startswith(('=','+','-','@','\t','\r','\n')) else value
            writer.writerow([cell(k) for k in fields])
            for feature in features:writer.writerow([cell((feature.get('properties') or {}).get(k)) for k in fields])
        files.extend(['output.geojson','table.csv'])
    summary=html.escape(str(result.get('summary','Spatial analysis completed')))
    steps=''.join('<li>'+html.escape(str(op))+'</li>' for op in result.get('operations',[result.get('operation','Analysis')]))
    (root/'report.html').write_text('<!doctype html><html lang="en"><meta charset="utf-8"><title>S3Geo analysis report</title><body><h1>Spatial analysis report</h1><p>'+summary+'</p><h2>Operations</h2><ol>'+steps+'</ol><p>Engine: Smart Spatial System. Review coordinate systems and source data before using results.</p></body></html>',encoding='utf-8')
    files.append('report.html')
    return files

def _child(job,root,executor,parent_pid=None):
    if hasattr(os,'setsid'):os.setsid()
    if __import__('sys').platform=='linux':
        import ctypes
        ctypes.CDLL(None).prctl(1,signal.SIGKILL)
        if parent_pid is not None and os.getppid()!=parent_pid:os._exit(1)
    os.environ['OPENBLAS_NUM_THREADS']='1';os.environ['OMP_NUM_THREADS']='1'
    import resource
    resource.setrlimit(resource.RLIMIT_FSIZE,(250*1024*1024,250*1024*1024))
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    resource.setrlimit(resource.RLIMIT_AS,(1024*1024*1024,1024*1024*1024))
    try:
        result=executor(job,root)
        Path(root,'result.tmp').write_text(json.dumps(result,ensure_ascii=False,default=str),encoding='utf-8')
        Path(root,'result.tmp').replace(Path(root,'result.json'))
    except Exception as exc:
        import logging,traceback
        frames=traceback.extract_tb(exc.__traceback__)
        logging.getLogger(__name__).error('Analysis subprocess failed exception=%s locations=%s',type(exc).__name__,[(Path(f.filename).name,f.lineno,f.name) for f in frames])
        from s3geo_public.store import QuotaExceeded
        Path(root,'failure').write_text('model_quota_exceeded' if isinstance(exc,QuotaExceeded) else 'analysis_failed')

def stop(process):
    if process.is_alive():
        try:os.killpg(process.pid,signal.SIGTERM)
        except ProcessLookupError:process.terminate()
        process.join(1)
    if process.is_alive():
        try:os.killpg(process.pid,signal.SIGKILL)
        except ProcessLookupError:process.kill()
        process.join(2)

def run_isolated(job,root,timeout=900,executor=execute,heartbeat=None):
    Path(root).mkdir(parents=True,exist_ok=True)
    process=multiprocessing.get_context('spawn').Process(target=_child,args=(job,root,executor,os.getpid()))
    started=time.monotonic();last=started
    process.start()
    try:
        while process.is_alive():
            now=time.monotonic()
            if now-started>=timeout:return None,'analysis_timeout'
            if sum(f.stat().st_size for f in Path(root).rglob('*') if f.is_file())>250*1024*1024:return None,'output_quota_exceeded'
            if heartbeat and now-last>=10:
                if not heartbeat():return None,'job_cancelled'
                last=now
            process.join(.1)
        output=Path(root,'result.json')
        if process.exitcode!=0 or not output.exists():
            import logging
            logging.getLogger(__name__).error('Analysis subprocess exitcode=%s output_present=%s',process.exitcode,output.exists())
            failure=Path(root,'failure')
            code='model_quota_exceeded' if failure.exists() and failure.read_text()=='model_quota_exceeded' else 'analysis_failed'
            return None,code
        return json.loads(output.read_text(encoding='utf-8')),None
    finally:stop(process)

def cleanup_failed(root,store,reservation):
    import shutil
    try:
        if root.exists():shutil.rmtree(root)
    except OSError:
        # Keep quota reserved when physical cleanup failed; maintenance retries it.
        return False
    store.reservation_state(reservation,'released')
    return True

def claim_with_retry(store,wait=time.sleep):
    import psycopg,logging
    delay=1
    while True:
        try:return store.claim()
        except psycopg.Error:
            logging.getLogger(__name__).warning('Database unavailable; retrying claim')
            wait(delay);delay=min(30,delay*2)

def main():
    from s3geo_public.settings import Settings
    from s3geo_public.store import Store,QuotaExceeded
    from s3geo_public.resources import tenant_root
    settings=Settings();settings.require_production();store=Store(settings.database_url)
    from s3geo_public.storage import StorageService
    from s3geo_public.admin_settings import effective_section
    storage=StorageService(settings)
    while True:
        job=claim_with_retry(store)
        if not job:time.sleep(2);continue
        reservation=None
        durable_started=False
        artifacts=[]
        root=tenant_root(settings,job['owner_id'])/'jobs'/str(job['id'])
        try:
            policy=job['body'].get('_policy') or {section:effective_section(store,section) for section in ('storage','execution')}
            with store.connection() as c:
                used=c.execute("SELECT coalesce(sum(bytes),0) AS n FROM reservations WHERE owner_id=%s AND state IN ('pending','committed')",(job['owner_id'],)).fetchone()['n']
                user=c.execute('SELECT quota_bytes FROM users WHERE id=%s',(job['owner_id'],)).fetchone()
            limit=min(policy['storage']['quota_bytes'],user['quota_bytes']) if user and user['quota_bytes'] is not None else policy['storage']['quota_bytes']
            budget=min(250*1024*1024,limit-used)
            if budget<=0:raise QuotaExceeded()
            reservation=store.reserve(str(job['owner_id']),budget,limit=limit,storage_key='jobs/'+str(job['id']))
            with store.connection() as c:c.execute('UPDATE jobs SET reservation_id=%s WHERE id=%s',(reservation,job['id']))
            result,error=run_isolated(job,str(root),timeout=policy['execution']['timeout_seconds'],heartbeat=lambda:store.heartbeat(job['id']))
            if error:store.finish(job['id'],error=error)
            else:
                files=write_artifacts(result,root)
                total=sum((root/name).stat().st_size for name in files)
                if total>budget:raise QuotaExceeded()
                for name in files:
                    from psycopg.types.json import Jsonb
                    artifact=storage.prepare(str(job['owner_id']),root/name,category='jobs')
                    artifact=dict(artifact,name=name,download_url='/api/v1/analysis-jobs/'+str(job['id'])+'/files/'+name)
                    artifacts.append(artifact)
                    with store.connection() as c:
                        c.execute('UPDATE reservations SET storage_key=NULL,object_metadata=%s WHERE id=%s',(Jsonb(artifacts),reservation))
                        c.execute('UPDATE jobs SET result=%s WHERE id=%s',(Jsonb({'artifacts':artifacts,'_storage_incomplete':True}),job['id']))
                    durable_started=True
                    storage.persist(str(job['owner_id']),root/name,category='jobs',prepared=artifact)
                    with store.connection() as c:c.execute('UPDATE jobs SET result=%s WHERE id=%s',(Jsonb({'artifacts':artifacts,'_storage_incomplete':True}),job['id']))
                summary=result.get('summary') or result.get('message') or result.get('answer') or 'Spatial analysis completed'
                response={'summary':str(summary)[:16000],'artifacts':artifacts,
                    'map_url':'/results/'+str(job['id'])}
                store.finish(job['id'],result=response,reservation=reservation,bytes=total)
                import shutil
                shutil.rmtree(root)
        except QuotaExceeded:store.finish(job['id'],error='storage_quota_exceeded')
        except Exception:
            import logging
            logging.getLogger(__name__).error('Job failed; recovery will reconcile lease and quota')
            try:store.finish(job['id'],error='worker_error')
            except Exception:pass
        finally:
            if reservation:
                try:
                    if store.job(str(job['owner_id']),job['id'])['status']!='succeeded':
                        if durable_started:
                            # Ambiguous remote writes must not silently release their quota.
                            with store.connection() as c:c.execute('UPDATE reservations SET storage_key=NULL WHERE id=%s',(reservation,))
                        else:cleanup_failed(root,store,reservation)
                except Exception:
                    import logging
                    logging.getLogger(__name__).warning('Quota settlement deferred to reconciliation')

if __name__=='__main__':main()
