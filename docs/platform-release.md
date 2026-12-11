# Integrated platform: operation and release

## Product and core boundary

All product code lives in this repository. `core.lock.json` remains pinned to Smart Spatial System 0.7.0 at `302759b052032b92ba1db69ed7941cf132a69b1c`. No upstream source changes are required. The installed-core inventory and each capability's product disposition are recorded in `core-capability-matrix.json`: 102 installed capabilities in the tested environment; 69 computation capabilities mapped to the planner. External IO/file capabilities remain package-only until their execution boundary is explicitly implemented and tested.

The public site, account, workbench, result views and administration are English. The same frontend image serves s3geo.com, live.s3geo.com and the human-facing MCP pages. The live hostname opens the private workbench; `/workspace` is a same-origin fallback. `/mcp` on the MCP host remains the protocol, while human guidance is `/docs`. Browser and MCP use the same owned project/dataset/job resources. Administration is at `/admin` and cannot be accessed with analysis PATs.

## Configuration

Use `.env.coolify.example` as the list of deployment variables. Actual credentials belong in Coolify secrets, not git, frontend build arguments, screenshots or chat.

- `S3GEO_STORAGE_BACKEND=local` keeps local private storage for development and controlled rollout.
- For ParsPack, set backend `s3`, choose a **new immutable** profile such as `parspack-primary-v1`, and set the HTTPS endpoint, private bucket, region, addressing style, access key and secret key.
- `S3GEO_STORAGE_PROFILES_JSON` retains previous profiles during migration. Do not reuse a profile identifier for a different bucket or endpoint. Existing local-v1 resources remain readable after selecting S3.
- `S3GEO_LLM_API_KEY` and `S3GEO_LLM_BASE_URL` configure the server-side provider. Admin execution settings select the model and enable planned workflows. A provider URL or key cannot be supplied by an analysis request.
- Leave `S3GEO_ADMIN_REQUIRE_MFA=true` in production. Admin access checks the signed access token's `amr` array for `otp`, not a browser-supplied field or an unverified claim.

Storage is backend mediated; it does not depend on browser CORS or public buckets. The connection test writes, reads and deletes a unique small object only when an owner explicitly invokes it in admin. This verifies the actual endpoint's behavior; local/mock tests are not evidence of live ParsPack connectivity.

## Domain and identity rollout

Route s3geo.com, live.s3geo.com and mcp.s3geo.com to the S3Geo frontend service in the **existing S3Geo Coolify resource**. Route the configured auth origin to the identity service. No global proxy changes, shared-volume deletion or unrelated service restart is needed.

For fresh realm imports, the tracked realm includes the exact live callback and origin and an AMR mapper. An existing Keycloak realm is **not updated by importing the same realm name on restart**. Before enabling live login, explicitly add `https://live.s3geo.com/api/v1/auth/callback` and its web origin to the existing `s3geo-web` client; add the tracked `oidc-amr-mapper`. Configure an OTP authenticator for admin users and its authentication-method reference so the signed access token contains `amr: ["pwd", "otp"]`. Verify actual claims and privileged access in staging without displaying tokens. User credentials and MFA enrollment remain with Keycloak.

Apply the additive product migration with `python -m s3geo_public.manage migrate` (the Compose migration service does this). After the intended owner signs in, obtain their product UUID from the account page, then run `python -m s3geo_public.manage bootstrap-owner --user-id UUID` in the backend operator console. This is explicit and refuses to replace an existing active owner. Do not disable MFA to work around an incomplete issuer setup.

Both Compose definitions now pass storage/provider configuration to API, worker and maintenance. Maintenance has an egress-capable application network for private S3 cleanup; PostgreSQL remains internal. The release image tag must refer to the tested product commit. No production rollout was performed by this implementation session.

## Data, jobs and recovery

Supported imports: GeoJSON, CSV with longitude/latitude or lon/lat, CRS-declared GeoPackage and a bounded zipped shapefile. GeoTIFF has an authenticated WGS84 grayscale thumbnail. Stored rasters above two million band-cells remain previewable but are marked unavailable for in-memory analysis. The global upload cap is 100 MiB; owner quotas and lower limits are enforced transactionally. A small quota can accept a small upload rather than reserving the entire global cap.

Four explicit vector operations run deterministically. Planned workflows use the upstream QuerySpec/planner/DAG executor against owned layer aliases (`layer_1`, `layer_2`, ...), a computation-only registry and validated parameters. Input attribute values are not sampled to the model. Request text and layer descriptors are treated as untrusted content. Planned preview generates and validates without executing capabilities; preview requests are bounded to one per owner and two globally. Execution currently regenerates and validates the plan: preview is not an immutable approval token for an identical later plan.

Jobs snapshot policy revisions and record the engine version. Outputs include JSON, a WGS84 vector map/GeoJSON and CSV where available, or georeferenced GeoTIFF and PNG for raster output, plus an escaped HTML report. Reports are HTML, not upstream PDF parity. All downloads check ownership; internal storage keys/profiles are excluded from public resource responses.

Upload and output object keys/checksums are journaled before transfer. Failed deletion retains quota, and hourly reconciliation retries known-object deletion before releasing it. Completion and output-quota commitment share a database transaction. Very old reservations without object journals require manual inventory; dry-run maintenance reports them rather than guessing object ownership. `python -m s3geo_public.maintenance` is dry-run; `--apply` performs cleanup according to the admin retention policy.

Admin settings have revision checks and application modes. Existing jobs retain snapshots; new settings affect subsequent jobs. User role/quota changes and job cancellation are audited. Cancellation is a request acknowledged by the worker heartbeat; the panel does not claim immediate process termination. The worker kills the job process group when cancellation is observed.

## Verification commands

Install the locked public dependencies and the pinned core wheel in an isolated Python 3.12 environment. Set `S3GEO_TEST_DATABASE_URL` to a disposable PostgreSQL database; the suite creates a separate schema per test.

```bash
PYTHONPATH=services/public_api python -m pytest services/public_api/tests tests -q
python -m pytest backend/tests/test_coolify_compose_isolation.py -q
cd frontend
npm test -- --run
npm run lint
npm run build
```

Run the legacy isolation check separately because its conftest inserts the legacy backend on Python's import path, which would otherwise mask the pinned installed package. The build prerenders public route content. Frontend screenshots are in `output/platform/`; authenticated state behavior also has component tests. Real public login, two external MCP clients, ParsPack service access, DNS/TLS, capacity and coordinated DB/object restore require operator staging evidence.

## Remaining release and parity work

This is a functional integrated implementation, not evidence that the full approved production program has shipped. Complete upstream frontend parity, external connector execution, richer structured content editing/plugin parameter controls, immutable reviewed-plan execution and a practiced backup/restore remain separate completion items. Existing admin content policy covers announcements/notices, not an unrestricted CMS. Provider credentials and infrastructure trust changes remain deployment operations. No production data was migrated and no remote DNS/resource was changed.
