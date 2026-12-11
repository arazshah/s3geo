"""Privileged database operations serialized with role/settings changes."""
from uuid import uuid4
from psycopg.types.json import Jsonb
from s3geo_public.store import Conflict,NotFound
from s3geo_public.admin_settings import SCHEMAS,MODES,validate_section

UNSET=object()

class AdminStore:
    def __init__(self,store):self.store=store
    def lock(self,c):c.execute('SELECT pg_advisory_xact_lock(782345619)')
    def audit(self,c,actor,action,target,reason,revision=None,details=None,outcome='success'):
        c.execute('INSERT INTO admin_audit(id,actor_id,action,target,reason,revision,details,outcome) VALUES (%s,%s,%s,%s,%s,%s,%s,%s)',(uuid4(),actor,action,str(target),reason,revision,Jsonb(details or {}),outcome))
    def role(self,owner):
        with self.store.connection() as c:
            row=c.execute('SELECT role FROM users WHERE id=%s AND disabled_at IS NULL AND deleted_at IS NULL',(owner,)).fetchone()
            return row['role'] if row else 'member'
    def authorize(self,c,actor,roles):
        row=c.execute('SELECT role FROM users WHERE id=%s AND disabled_at IS NULL AND deleted_at IS NULL',(actor,)).fetchone()
        if not row or row['role'] not in roles:raise PermissionError()
    def bootstrap_owner(self,owner):
        with self.store.connection() as c:
            self.lock(c)
            if c.execute("SELECT 1 FROM users WHERE role='owner' AND disabled_at IS NULL AND deleted_at IS NULL").fetchone():raise Conflict('An owner already exists')
            c.execute("INSERT INTO users(id,role) VALUES (%s,'owner') ON CONFLICT(id) DO UPDATE SET role='owner',disabled_at=NULL,deleted_at=NULL,updated_at=now()",(owner,))
            self.audit(c,owner,'bootstrap_owner',owner,'Explicit operator bootstrap')
    def users(self,limit=100,offset=0):
        with self.store.connection() as c:return c.execute('SELECT id,role,quota_bytes,disabled_at,created_at FROM users WHERE deleted_at IS NULL ORDER BY created_at,id LIMIT %s OFFSET %s',(limit,offset)).fetchall()
    def change_user(self,actor,target,role=None,disabled=None,reason='',quota_bytes=UNSET):
        with self.store.connection() as c:
            self.lock(c)
            authority=c.execute('SELECT role FROM users WHERE id=%s AND disabled_at IS NULL AND deleted_at IS NULL',(actor,)).fetchone()
            if not authority or authority['role']!='owner':raise PermissionError()
            row=c.execute('SELECT role,disabled_at FROM users WHERE id=%s AND deleted_at IS NULL FOR UPDATE',(target,)).fetchone()
            if not row:raise NotFound()
            if row['role']=='owner' and row['disabled_at'] is None and (role not in (None,'owner') or disabled is True):
                if c.execute("SELECT count(*) AS n FROM users WHERE role='owner' AND disabled_at IS NULL AND deleted_at IS NULL").fetchone()['n']<=1:raise Conflict('Last owner is protected')
            c.execute('UPDATE users SET role=coalesce(%s,role),disabled_at=CASE WHEN %s::boolean IS NULL THEN disabled_at WHEN %s THEN now() ELSE NULL END,updated_at=now() WHERE id=%s',(role,disabled,disabled,target))
            if quota_bytes is not UNSET:
                c.execute('UPDATE users SET quota_bytes=%s WHERE id=%s',(quota_bytes,target))
            if disabled:
                c.execute('DELETE FROM web_sessions WHERE owner_id=%s',(target,))
                c.execute('UPDATE personal_tokens SET revoked_at=now() WHERE owner_id=%s AND revoked_at IS NULL',(target,))
            details={'role':role,'disabled':disabled}
            if quota_bytes is not UNSET:details['quota_bytes']=quota_bytes
            self.audit(c,actor,'change_user',target,reason,details=details)
    def settings(self):
        with self.store.connection() as c:
            rows=c.execute('SELECT DISTINCT ON(section) section,revision,value FROM admin_settings ORDER BY section,revision DESC').fetchall()
        values={r['section']:r for r in rows}
        return [dict(section=s,revision=values.get(s,{}).get('revision',0),value=validate_section(s,values.get(s,{}).get('value',{})),application_mode=MODES[s]) for s in SCHEMAS]
    def write_settings(self,actor,section,expected_revision,value,reason):
        value=validate_section(section,value)
        with self.store.connection() as c:
            self.lock(c)
            self.authorize(c,actor,('owner',) if section=='storage' else ('owner','administrator'))
            row=c.execute('SELECT coalesce(max(revision),0) AS revision FROM admin_settings WHERE section=%s',(section,)).fetchone()
            if row['revision']!=expected_revision:raise Conflict('Settings revision changed')
            revision=expected_revision+1
            c.execute('INSERT INTO admin_settings(section,revision,value,actor_id,reason) VALUES (%s,%s,%s,%s,%s)',(section,revision,Jsonb(value),actor,reason))
            # Values intentionally omitted: even future secret-like fields cannot leak via audit.
            self.audit(c,actor,'write_settings',section,reason,revision,{'changed_fields':sorted(value)})
        return dict(section=section,revision=revision,value=value,application_mode=MODES[section])
    def overview(self):
        with self.store.connection() as c:
            return {'users':c.execute('SELECT count(*) AS count FROM users WHERE deleted_at IS NULL').fetchone()['count'],'jobs':c.execute('SELECT status,count(*) AS count FROM jobs WHERE deleted_at IS NULL GROUP BY status').fetchall(),'worker_status':'not_observed'}
    def jobs(self,limit=100,offset=0):
        with self.store.connection() as c:return c.execute('SELECT id,owner_id,project_id,status,error_code,created_at,updated_at FROM jobs WHERE deleted_at IS NULL ORDER BY created_at DESC LIMIT %s OFFSET %s',(limit,offset)).fetchall()
    def cancel(self,actor,id,reason):
        with self.store.connection() as c:
            self.lock(c)
            self.authorize(c,actor,('owner','administrator','operator'))
            row=c.execute("UPDATE jobs SET status='cancelled',updated_at=now() WHERE id=%s AND status IN ('queued','running') RETURNING id",(id,)).fetchone()
            if not row:raise Conflict('Job is absent or already finished')
            self.audit(c,actor,'cancel_job',id,reason)
        return {'id':str(id),'status':'cancelled','termination':'worker_acknowledgement_pending'}
    def storage_test_event(self,actor,reason,ok):
        with self.store.connection() as c:
            self.audit(c,actor,'storage_test','deployment_profile',reason,details={'ok':bool(ok)},outcome='success' if ok else 'failure')
    def events(self,limit=100,offset=0):
        with self.store.connection() as c:return c.execute('SELECT * FROM admin_audit ORDER BY created_at DESC LIMIT %s OFFSET %s',(limit,offset)).fetchall()
