CREATE TABLE IF NOT EXISTS users (
 id UUID PRIMARY KEY, disabled_at TIMESTAMPTZ,
 created_at TIMESTAMPTZ NOT NULL DEFAULT now(), updated_at TIMESTAMPTZ NOT NULL DEFAULT now(), deleted_at TIMESTAMPTZ
);
CREATE TABLE IF NOT EXISTS resources (
 id UUID PRIMARY KEY, owner_id UUID NOT NULL, kind TEXT NOT NULL,
 project_id UUID, data JSONB NOT NULL, created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
 updated_at TIMESTAMPTZ NOT NULL DEFAULT now(), deleted_at TIMESTAMPTZ
);
CREATE INDEX IF NOT EXISTS resource_owner ON resources(owner_id,kind) WHERE deleted_at IS NULL;
CREATE TABLE IF NOT EXISTS jobs (
 id UUID PRIMARY KEY, owner_id UUID NOT NULL, project_id UUID NOT NULL,
 body JSONB NOT NULL, body_hash TEXT NOT NULL, idempotency_key TEXT NOT NULL,
 status TEXT NOT NULL DEFAULT 'queued', result JSONB, error_code TEXT,
 lease_until TIMESTAMPTZ, created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
 updated_at TIMESTAMPTZ NOT NULL DEFAULT now(), deleted_at TIMESTAMPTZ,
 UNIQUE(owner_id,idempotency_key),
 CHECK(status IN ('queued','running','succeeded','failed','cancelled'))
);
CREATE INDEX IF NOT EXISTS queued_jobs ON jobs(created_at) WHERE status='queued' AND deleted_at IS NULL;
CREATE TABLE IF NOT EXISTS personal_tokens (
 id UUID PRIMARY KEY, owner_id UUID NOT NULL, name TEXT NOT NULL, digest TEXT NOT NULL UNIQUE,
 scopes JSONB NOT NULL, expires_at TIMESTAMPTZ NOT NULL, revoked_at TIMESTAMPTZ,
 created_at TIMESTAMPTZ NOT NULL DEFAULT now(), updated_at TIMESTAMPTZ NOT NULL DEFAULT now(), deleted_at TIMESTAMPTZ
);
CREATE TABLE IF NOT EXISTS reservations (
 id UUID PRIMARY KEY, owner_id UUID NOT NULL, bytes BIGINT NOT NULL CHECK(bytes>=0),
 state TEXT NOT NULL DEFAULT 'pending', created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
 updated_at TIMESTAMPTZ NOT NULL DEFAULT now(), deleted_at TIMESTAMPTZ
);
CREATE TABLE IF NOT EXISTS web_sessions (
 digest TEXT PRIMARY KEY, owner_id UUID, value TEXT NOT NULL,
 expires_at TIMESTAMPTZ NOT NULL, created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS audit_events (
 id UUID PRIMARY KEY, owner_id UUID NOT NULL, action TEXT NOT NULL, resource_id UUID,
 created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
ALTER TABLE jobs ADD COLUMN IF NOT EXISTS reservation_id UUID;
ALTER TABLE reservations ADD COLUMN IF NOT EXISTS storage_key TEXT;
