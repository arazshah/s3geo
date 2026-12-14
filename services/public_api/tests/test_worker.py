import os,time
from uuid import uuid4
import pytest
from s3geo_public.worker import run_isolated
from s3geo_public.store import Store

def slow(job,root):
    time.sleep(20)
    return {'ok':True}

def success(job,root):return {'summary':'done'}

def test_timeout_stops_process_and_success_returns_result(tmp_path):
    started=time.monotonic()
    result,error=run_isolated({},str(tmp_path),timeout=.2,executor=slow)
    assert error=='analysis_timeout'
    assert time.monotonic()-started<5
    result,error=run_isolated({},str(tmp_path),timeout=10,executor=success)
    assert result=={'summary':'done'} and error is None

def writes_then_fails(job,root):
    from pathlib import Path
    Path(root,'partial.bin').write_bytes(b'partial')
    raise ValueError('failed')

def test_failed_job_cleanup_precedes_quota_release(tmp_path):
    from s3geo_public.worker import cleanup_failed
    root=tmp_path/'job';root.mkdir();(root/'partial').write_text('data')
    class Ledger:
        calls=[]
        def reservation_state(self,id,state):
            assert not root.exists()
            self.calls.append(state)
    ledger=Ledger();cleanup_failed(root,ledger,'id')
    assert ledger.calls==['released']

def test_claim_recovers_from_database_outage_with_backoff():
    import psycopg
    from s3geo_public.worker import claim_with_retry
    class Recovering:
        calls=0
        def claim(self):
            self.calls+=1
            if self.calls<3:raise psycopg.OperationalError('unavailable')
            return {'id':'recovered'}
    waits=[]
    assert claim_with_retry(Recovering(),wait=waits.append)=={'id':'recovered'}
    assert waits==[1,2]

def model_quota_exceeded(job,root):
    from s3geo_public.store import QuotaExceeded
    raise QuotaExceeded('Private details must never escape')

def test_model_quota_error_survives_isolation_without_private_details(tmp_path):
    result,error=run_isolated({},str(tmp_path),timeout=10,executor=model_quota_exceeded)
    assert result is None
    assert error=='model_quota_exceeded'
