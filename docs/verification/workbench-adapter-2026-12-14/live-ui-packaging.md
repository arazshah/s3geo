# Original workbench UI: deployment integration

The API image now downloads and verifies `deploy/frontend.lock.json` in a separate build stage, then copies the unchanged upstream 0.8.0 dist into `/opt/s3geo/workbench`. The host bootstrap remains a separate S3Geo file. The existing publicapp frontend image stays in place for the main and administration sites.

Set `S3GEO_WORKBENCH_ARTIFACT_DIR=/opt/s3geo/workbench` in the deployment environment to enable the shell. Both release and Coolify compose files pass this optional variable only to the API service. Leaving it empty keeps the shell disabled; live host root then returns the API's 404 for `/live`.

Nginx selects `/live` internally for `live.s3geo.com/`. Other host roots keep the publicapp shell. `/host/` and `/workbench/` proxy to the API. API response buffering is disabled for streaming downloads. Both shell and proxy CSP permit the OpenStreetMap and CARTO tile image hosts used by the original workbench; script and API connection sources remain same-origin.

The host download sink streams authenticated fetch responses through File System Access when the browser permits its save picker. The supplied AbortSignal cancels that stream and aborts the destination. If the picker is unavailable or cannot open after the asynchronous fetch, the sink cancels that initial response and starts a fresh, same-origin authenticated browser download. This fallback does not build a Blob or impose a 64 MiB limit. It hands cancellation and progress to the browser's Downloads manager and explicitly says so in the notice. It cannot promise in-app cancellation or detect completion/HTTP errors after this handoff. Session expiry between fetch and handoff may fail the new request. Cancelling an opened save picker is respected and does not trigger a fallback download.

Validation on 2026-12-14:

- RED: deployment packaging test failed before implementation; sink test failed because no download sink was installed.
- GREEN: 24 tests passed against an isolated PostgreSQL schema and the actual `/tmp/s3geo-workbench-080` artifact (`test_workbench_gateway.py`, `test_deployment.py`, `test_workbench_artifact.py`, `test_workbench_download.py`).
- Node's real Web Streams exercised a 65 MiB response, streaming cancellation of source and destination, pre-aborted request, user picker cancellation, native fallback and rejection of an external URL. The save picker and DOM were mocked; this does not prove a real browser's permission behavior.
- The actual `nginx:1.27-alpine` image accepted the generated configuration. An isolated Docker network with a sentinel API verified live root routing, main/admin publicapp roots, bootstrap routing and asset routing. Temporary containers and network were removed.

No release image build, registry push, merge, or production rollout was performed by the implementation agent. A release must include the newly built API and frontend images; merely setting the variable on an older image cannot enable these routes. Real OIDC/SMTP, model quota/runtime acceptance and full deployment acceptance are separate checks and are not marked complete here.
