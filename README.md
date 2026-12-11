# S3Geo

The English web platform around [Smart Spatial System](https://github.com/arazshah/smart_spatial_system), the independent Python geospatial engine. This repository owns the public website, private browser workbench, account/data ownership, administration, storage and public MCP boundary. The engine is installed from the exact commit in `core.lock.json`; it is not modified here.

- **Website:** product, capabilities, use cases, developer and MCP documentation.
- **Workbench:** projects, private vector/raster data, maps, tables, history and durable downloads. `live.s3geo.com` opens the workbench; `/workspace` is the same-origin fallback.
- **Administration:** browser-session/MFA protected roles, user quotas, validated settings revisions, execution policies, job cancellation, storage tests and audit.
- **Storage:** local development or private ParsPack-compatible S3, exact object journals, retained profiles, checksums and quota-aware recovery.
- **Analysis:** deterministic vector operations and 69 reviewed computation capabilities available through the upstream planner when a provider is configured; owned multilayer and raster inputs, map/CSV/GeoTIFF/PNG/HTML outputs.

Start with [operation and release instructions](docs/platform-release.md), [approved design](docs/platform-design.md), [capability matrix](docs/core-capability-matrix.json) and [implementation status](docs/platform-execution-state.md).

## Verify

Use an isolated Python 3.12 environment with `services/public_api/requirements.lock` and the core installed at the locked commit. `S3GEO_TEST_DATABASE_URL` must refer to disposable PostgreSQL; every DB test uses its own schema.

```bash
PYTHONPATH=services/public_api python -m pytest services/public_api/tests tests -q
python -m pytest backend/tests/test_coolify_compose_isolation.py -q
cd frontend
npm ci
npm test -- --run
npm run lint
npm run build
```

Keep the legacy test invocation separate: its conftest inserts the old backend on Python's import path. Legacy `backend/` and its development Compose remain for compatibility and unrelated ongoing work; the public image does not copy or execute that backend.

## Release status

Local implementation and verification are distinct from production operation. Live ParsPack credentials, public identity/MFA callbacks, domain/TLS routing, external client interoperability, capacity and coordinated backup/restore need staging evidence before release. The product does not expose the original shared-key core API or every file/network/database plugin to users. No `down -v`, prune, global proxy edit or unrelated Coolify restart is required.
