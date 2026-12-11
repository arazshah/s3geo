"""Transactional ownership and durable job metadata. No GIS payload is executable here."""
import hashlib
import hmac
import json
import secrets
from datetime import datetime, timedelta, timezone
from pathlib import Path
from uuid import uuid4
import psycopg
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

class NotFound(Exception): pass
class Conflict(Exception): pass
class QuotaExceeded(Exception): pass

class Store:
    def __init__(self, url): self.url = url
    def connection(self): return psycopg.connect(self.url, row_factory=dict_row)
    def migrate(self):
        with self.connection() as c:
            c.execute('SELECT pg_advisory_xact_lock(782345612)')
            c.execute(Path(__file__).with_name('schema.sql').read_text())
    def lock_owner(self,c,owner):
        c.execute('INSERT INTO users(id) VALUES (%s) ON CONFLICT DO NOTHING',(owner,))
        row=c.execute('SELECT disabled_at FROM users WHERE id=%s FOR UPDATE',(owner,)).fetchone()
        if row['disabled_at']: raise NotFound()
    def is_disabled(self,owner):
        with self.connection() as c:
            row=c.execute('SELECT disabled_at FROM users WHERE id=%s',(owner,)).fetchone()
            return bool(row and row['disabled_at'])
    def disable(self,owner):
        with self.connection() as c:
            # Keep legacy operator calls under the same owner invariant as admin APIs.
            c.execute('SELECT pg_advisory_xact_lock(782345619)')
            row=c.execute('SELECT role,disabled_at FROM users WHERE id=%s FOR UPDATE',(owner,)).fetchone()
            if row and row['role']=='owner' and row['disabled_at'] is None:
                if c.execute("SELECT count(*) AS n FROM users WHERE role='owner' AND disabled_at IS NULL AND deleted_at IS NULL").fetchone()['n']<=1:raise Conflict('Last owner is protected')
            c.execute('INSERT INTO users(id,disabled_at) VALUES (%s,now()) ON CONFLICT(id) DO UPDATE SET disabled_at=now()',(owner,))
    def create_resource(self,owner,kind,data,project_id=None):
        with self.connection() as c:
            self.lock_owner(c,owner)
            if project_id: self._resource(c,owner,project_id,'project')
            row=c.execute('INSERT INTO resources(id,owner_id,kind,project_id,data) VALUES (%s,%s,%s,%s,%s) RETURNING *',
                (uuid4(),owner,kind,project_id,Jsonb(data))).fetchone()
            c.execute('INSERT INTO audit_events(id,owner_id,action,resource_id) VALUES (%s,%s,%s,%s)',(uuid4(),owner,'create_'+kind,row['id']))
            return row
    def _resource(self,c,owner,id,kind=None):
        row=c.execute('SELECT * FROM resources WHERE id=%s AND owner_id=%s AND deleted_at IS NULL',(id,owner)).fetchone()
        if not row or (kind and row['kind']!=kind): raise NotFound()
        return row
    def resource(self,owner,id,kind=None):
        with self.connection() as c: return self._resource(c,owner,id,kind)
    def list_resources(self,owner,kind,project_id=None,limit=100,offset=0):
        with self.connection() as c:
            return c.execute('SELECT * FROM resources WHERE owner_id=%s AND kind=%s AND deleted_at IS NULL AND (%s::uuid IS NULL OR project_id=%s) ORDER BY created_at,id LIMIT %s OFFSET %s',
                (owner,kind,project_id,project_id,min(limit,100),offset)).fetchall()
    def delete_resource(self,owner,id):
        with self.connection() as c:
            self.lock_owner(c,owner)
            row=self._resource(c,owner,id)
            if row['kind']=='project':
                if c.execute('SELECT 1 FROM resources WHERE project_id=%s AND deleted_at IS NULL LIMIT 1',(id,)).fetchone(): raise Conflict()
            if c.execute("SELECT 1 FROM jobs WHERE owner_id=%s AND status IN ('queued','running') AND (project_id=%s OR body->'dataset_ids' ? %s) LIMIT 1",(owner,row['project_id'] or id,str(id))).fetchone(): raise Conflict()
            c.execute('UPDATE resources SET deleted_at=now() WHERE id=%s',(id,))
    def submit(self,owner,body):
        canonical=json.dumps(body,sort_keys=True,separators=(',',':'),default=str)
        body=json.loads(canonical)
        hashed=hashlib.sha256(canonical.encode()).hexdigest()
        with self.connection() as c:
            self.lock_owner(c,owner)
            existing=c.execute('SELECT * FROM jobs WHERE owner_id=%s AND idempotency_key=%s',(owner,body['idempotency_key'])).fetchone()
            if existing:
                if existing['body_hash'] != hashed: raise Conflict()
                return existing
            from s3geo_public.admin_settings import SCHEMAS,validate_section
            rows=c.execute('SELECT DISTINCT ON(section) section,value,revision FROM admin_settings ORDER BY section,revision DESC').fetchall()
            policy={section:validate_section(section,{}) for section in SCHEMAS}
            revisions={}
            for entry in rows:
                policy[entry['section']]=validate_section(entry['section'],entry['value'])
                revisions[entry['section']]=entry['revision']
            operation=body.get('operation','auto')
            if operation!='auto' and operation not in policy['capabilities']['enabled']:
                raise Conflict('Analysis operation is disabled')
            body['_policy']=policy
            body['_settings_revisions']=revisions
            self._resource(c,owner,body['project_id'],'project')
            for ds in body['dataset_ids']:
                if str(self._resource(c,owner,ds,'dataset')['project_id'])!=body['project_id']: raise NotFound()
            count=c.execute("SELECT count(*) AS n FROM jobs WHERE owner_id=%s AND status='queued'",(owner,)).fetchone()['n']
            if count>=policy['execution']['max_queued_per_user']: raise QuotaExceeded()
            return c.execute('INSERT INTO jobs(id,owner_id,project_id,body,body_hash,idempotency_key) VALUES (%s,%s,%s,%s,%s,%s) RETURNING *',
                (uuid4(),owner,body['project_id'],Jsonb(body),hashed,body['idempotency_key'])).fetchone()
    def job(self,owner,id):
        with self.connection() as c:
            row=c.execute('SELECT * FROM jobs WHERE id=%s AND owner_id=%s AND deleted_at IS NULL',(id,owner)).fetchone()
            if not row: raise NotFound()
            return row
    def claim(self):
        with self.connection() as c:
            # Single worker release; global lock also prevents accidental duplicate worker claims.
            c.execute('SELECT pg_advisory_xact_lock(782345613)')
            c.execute("UPDATE jobs SET status='failed',error_code='worker_lost',updated_at=now() WHERE status='running' AND lease_until<now()")
            row=c.execute("SELECT j.* FROM jobs j JOIN users u ON u.id=j.owner_id WHERE j.status='queued' AND j.deleted_at IS NULL AND u.disabled_at IS NULL AND NOT EXISTS (SELECT 1 FROM jobs r WHERE r.owner_id=j.owner_id AND r.status='running') ORDER BY j.created_at LIMIT 1 FOR UPDATE OF j SKIP LOCKED").fetchone()
            if not row:return None
            return c.execute("UPDATE jobs SET status='running',lease_until=now()+interval '60 seconds',updated_at=now() WHERE id=%s RETURNING *",(row['id'],)).fetchone()
    def heartbeat(self,id):
        with self.connection() as c:
            return c.execute("UPDATE jobs SET lease_until=now()+interval '60 seconds',updated_at=now() WHERE id=%s AND status='running' RETURNING id",(id,)).fetchone() is not None
    def finish(self,id,result=None,error=None,reservation=None,bytes=None):
        with self.connection() as c:
            row=c.execute("UPDATE jobs SET status=%s,result=CASE WHEN %s THEN result ELSE %s END,error_code=%s,updated_at=now() WHERE id=%s AND status='running' RETURNING id",('failed' if error else 'succeeded',bool(error),Jsonb(result) if result is not None else None,error,id)).fetchone()
            if row and not error and reservation is not None:
                c.execute("UPDATE reservations SET bytes=%s,state='committed' WHERE id=%s",(bytes,reservation))
            return bool(row)
    def issue_token(self,owner,name,scopes,days,pepper):
        if not 1<=days<=90: raise ValueError('Invalid expiry')
        key='s3geo_'+secrets.token_urlsafe(32)
        digest=hmac.new(pepper.encode(),key.encode(),'sha256').hexdigest()
        with self.connection() as c:
            self.lock_owner(c,owner)
            row=c.execute('INSERT INTO personal_tokens(id,owner_id,name,digest,scopes,expires_at) VALUES (%s,%s,%s,%s,%s,%s) RETURNING id,name,scopes,expires_at,created_at',
                (uuid4(),owner,name,digest,Jsonb(scopes),datetime.now(timezone.utc)+timedelta(days=days))).fetchone()
            return key,row
    def token_owner(self,key,pepper):
        digest=hmac.new(pepper.encode(),key.encode(),'sha256').hexdigest()
        with self.connection() as c:
            row=c.execute('SELECT t.owner_id,t.scopes FROM personal_tokens t JOIN users u ON u.id=t.owner_id WHERE digest=%s AND revoked_at IS NULL AND expires_at>now() AND u.disabled_at IS NULL',(digest,)).fetchone()
            return (str(row['owner_id']),frozenset(row['scopes'])) if row else None
    def revoke_token(self,owner,id):
        with self.connection() as c:
            if not c.execute('UPDATE personal_tokens SET revoked_at=now() WHERE id=%s AND owner_id=%s RETURNING id',(id,owner)).fetchone(): raise NotFound()
    def tokens(self,owner):
        with self.connection() as c:
            return c.execute('SELECT id,name,scopes,expires_at,revoked_at,created_at FROM personal_tokens WHERE owner_id=%s ORDER BY created_at DESC',(owner,)).fetchall()
    def reserve(self,owner,bytes,limit=1073741824,storage_key=None):
        with self.connection() as c:
            self.lock_owner(c,owner)
            override=c.execute('SELECT quota_bytes FROM users WHERE id=%s',(owner,)).fetchone()['quota_bytes']
            if override is not None:limit=min(limit,override)
            used=c.execute("SELECT coalesce(sum(bytes),0) AS n FROM reservations WHERE owner_id=%s AND state IN ('pending','committed')",(owner,)).fetchone()['n']
            if bytes<0 or used+bytes>limit: raise QuotaExceeded()
            return c.execute('INSERT INTO reservations(id,owner_id,bytes,storage_key) VALUES (%s,%s,%s,%s) RETURNING id',(uuid4(),owner,bytes,storage_key)).fetchone()['id']
    def reservation_state(self,id,state):
        if state not in ('committed','released'): raise ValueError()
        with self.connection() as c: c.execute('UPDATE reservations SET state=%s,updated_at=now() WHERE id=%s',(state,id))
    def delete_job(self,owner,id):
        with self.connection() as c:
            self.lock_owner(c,owner)
            row=c.execute('SELECT status FROM jobs WHERE id=%s AND owner_id=%s AND deleted_at IS NULL FOR UPDATE',(id,owner)).fetchone()
            if not row:raise NotFound()
            if row['status'] in ('queued','running'):raise Conflict()
            c.execute('UPDATE jobs SET deleted_at=now(),updated_at=now() WHERE id=%s',(id,))
