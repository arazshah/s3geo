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
ALTER TABLE users ADD COLUMN IF NOT EXISTS role TEXT NOT NULL DEFAULT 'member' CHECK(role IN ('owner','administrator','operator','member'));
CREATE TABLE IF NOT EXISTS admin_settings (
 section TEXT NOT NULL, revision BIGINT NOT NULL CHECK(revision>0), value JSONB NOT NULL,
 actor_id UUID NOT NULL, reason TEXT NOT NULL, created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
 PRIMARY KEY(section,revision)
);
CREATE TABLE IF NOT EXISTS admin_audit (
 id UUID PRIMARY KEY, actor_id UUID NOT NULL, action TEXT NOT NULL, target TEXT NOT NULL,
 revision BIGINT, reason TEXT NOT NULL, details JSONB NOT NULL DEFAULT '{}',
 outcome TEXT NOT NULL DEFAULT 'success', created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

ALTER TABLE users ADD COLUMN IF NOT EXISTS quota_bytes BIGINT CHECK(quota_bytes IS NULL OR quota_bytes BETWEEN 1048576 AND 1099511627776);

ALTER TABLE reservations ADD COLUMN IF NOT EXISTS object_metadata jsonb;

CREATE TABLE IF NOT EXISTS integration_settings (
 section TEXT NOT NULL, revision BIGINT NOT NULL CHECK(revision>0),
 ciphertext TEXT NOT NULL, actor_id UUID NOT NULL,
 created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
 PRIMARY KEY(section,revision)
);

CREATE TABLE IF NOT EXISTS model_request_usage (
 owner_id UUID NOT NULL,
 usage_day DATE NOT NULL DEFAULT (CURRENT_TIMESTAMP AT TIME ZONE 'UTC')::date,
 requests BIGINT NOT NULL CHECK(requests >= 0),
 PRIMARY KEY(owner_id,usage_day)
);
