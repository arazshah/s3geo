"""Conservative central provider budget: one charge per actual HTTP attempt.

This is a UTC daily request budget, not token accounting. The transaction commits
before network IO, so failed/unknown calls and killed workers remain charged.
The server constructs this context from its authenticated principal or job owner.
"""
from dataclasses import dataclass
from uuid import UUID
from s3geo_public.store import NotFound, QuotaExceeded

@dataclass(frozen=True)
class ModelUsage:
    store: object
    owner_id: str
    request_id: str | None = None
    purpose: str = 'analysis'

    def _limit(self,c,owner):
        from s3geo_public.admin_settings import validate_section
        # Same owner row lock as submissions/disable; no in-process counters.
        user=c.execute('SELECT disabled_at,deleted_at FROM users WHERE id=%s FOR UPDATE',(owner,)).fetchone()
        if not user or user['disabled_at'] or user['deleted_at']:raise NotFound()
        row=c.execute("SELECT value FROM admin_settings WHERE section='execution' ORDER BY revision DESC LIMIT 1").fetchone()
        return validate_section('execution',row['value'] if row else {})['model_requests_per_day']

    def ensure_available(self):
        """Friendly submission preflight; charge remains authoritative under races."""
        owner=str(UUID(str(self.owner_id)))
        with self.store.connection() as c:
            limit=self._limit(c,owner)
            row=c.execute("SELECT requests FROM model_request_usage WHERE owner_id=%s AND usage_day=(CURRENT_TIMESTAMP AT TIME ZONE 'UTC')::date",(owner,)).fetchone()
            if (row['requests'] if row else 0)>=limit:raise QuotaExceeded('Daily central model request quota exceeded')

    def charge(self):
        owner=str(UUID(str(self.owner_id)))
        with self.store.connection() as c:
            limit=self._limit(c,owner)
            charged=c.execute("""INSERT INTO model_request_usage(owner_id,usage_day,requests)
                SELECT %s,(CURRENT_TIMESTAMP AT TIME ZONE 'UTC')::date,1 WHERE %s>0
                ON CONFLICT(owner_id,usage_day) DO UPDATE SET requests=model_request_usage.requests+1
                WHERE model_request_usage.requests<%s RETURNING requests""",(owner,limit,limit)).fetchone()
            if not charged:raise QuotaExceeded('Daily central model request quota exceeded')
            return charged['requests']
