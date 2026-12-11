# Local verification evidence

Verified 2026-12-11 for the uncommitted integrated implementation. This is not a production deployment report.

- 101 Python tests passed: public API, real isolated PostgreSQL, ownership, roles/MFA, per-user quota, revision races, upload/journal recovery, lifecycle, core boundary, preview and worker/artifact flows.
- Legacy Compose isolation test passed separately to avoid importing the old backend into pinned-core tests.
- 11 frontend tests passed; ESLint and TypeScript/Vite/prerender production build passed.
- Both Compose configurations validated using non-sensitive placeholders.
- API and frontend Docker images built locally with bounded build resources. API image includes core 0.7.0 and the reviewed computation inventory; frontend Nginx template checked separately.
- Real spawned upstream vector multilayer nearest-neighbor and raster NDVI tests passed. LLM responses were fixed test data; the algorithms, planner, executor, file exports and local object storage were real.
- Source/core checkout remained at its original local HEAD with the pre-existing untracked benchmarks directory; no upstream edits were made.
- Code review accepted the implementation slice after recovery fixes. Targeted security review accepted the untrusted-content and accounting fixes. Upload signatures now reject disguised GDAL/raster inputs before invoking native parsers.
- Desktop and 375px mobile Chromium UI inspected; screenshots: `output/platform/site-desktop.png`, `output/platform/site-mobile.png`. Authenticated component behavior is tested; no claim of real public OIDC browser QA.

Four non-failing warnings are from upstream rasterio/Affine deprecation. Frontend tooling also reports a Node URL API deprecation; lint/build succeed.

Still unverified: actual ParsPack credentials/endpoint, public identity/MFA callbacks, two external MCP clients, live DNS/TLS, production capacity and coordinated backup/restore. See `platform-release.md` for required operator steps and explicit parity limitations. No commit, push or remote rollout performed.
