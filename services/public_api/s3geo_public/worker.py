"""One bounded subprocess per analysis; transport lifetime does not own execution."""
import json
import multiprocessing
import os
import signal
import time
from pathlib import Path
from s3geo_public.core_adapter import execute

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
        Path(root,'failure').write_text('analysis_failed')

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
            return None,'analysis_failed'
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
    while True:
        job=claim_with_retry(store)
        if not job:time.sleep(2);continue
        reservation=None
        root=tenant_root(settings,job['owner_id'])/'jobs'/str(job['id'])
        try:
            reservation=store.reserve(str(job['owner_id']),250*1024*1024,storage_key='jobs/'+str(job['id']))
            with store.connection() as c:c.execute('UPDATE jobs SET reservation_id=%s WHERE id=%s',(reservation,job['id']))
            result,error=run_isolated(job,str(root),heartbeat=lambda:store.heartbeat(job['id']))
            if error:store.finish(job['id'],error=error)
            else:
                size=(root/'result.json').stat().st_size
                summary=result.get('summary') or result.get('message') or result.get('answer') or 'تحلیل انجام شد'
                response={'summary':str(summary)[:16000],'artifacts':[{'name':'result.json','size_bytes':size,
                    'download_url':'/api/v1/analysis-jobs/'+str(job['id'])+'/files/result.json'}],
                    'map_url':'/results/'+str(job['id'])}
                store.finish(job['id'],result=response)
                with store.connection() as c:c.execute("UPDATE reservations SET bytes=%s,state='committed' WHERE id=%s",(sum(p.stat().st_size for p in root.rglob('*') if p.is_file()),reservation))
        except QuotaExceeded:store.finish(job['id'],error='storage_quota_exceeded')
        except Exception:
            import logging
            logging.getLogger(__name__).error('Job failed; recovery will reconcile lease and quota')
            try:store.finish(job['id'],error='worker_error')
            except Exception:pass
        finally:
            if reservation:
                try:
                    if store.job(str(job['owner_id']),job['id'])['status']!='succeeded':cleanup_failed(root,store,reservation)
                except Exception:
                    import logging
                    logging.getLogger(__name__).warning('Quota settlement deferred to reconciliation')

if __name__=='__main__':main()
