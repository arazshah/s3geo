# Runtime and deployment

## Confirmed configuration

The backend requires Python >=3.11 (`backend/pyproject.toml`) and Docker installs `.[geo,pdf]`, including geopandas/rasterio and WeasyPrint. It also installs the native geospatial and PDF libraries used at runtime (`deploy/backend.Dockerfile:11-26`) and runs a PDF smoke test while building. `docker-compose.yaml` mounts one named volume at `/app/var`; backend defaults `SMART_SPATIAL_RUNTIME_DIR=/app/var` and plugin YAML at `/app/config/plugins`.

LLM environment names are inconsistent: `.env.example` supplies `OPENAI_BASE_URL`, `OPENAI_API_KEY`, `LLM_*_MODEL`, but QuerySpec's client also reads `LLM_BASE_URL` and defaults to AvalAI (`llm_spec_generator.py:61-72`). Intent planning requires a configured base URL (`llm_intent_planner.py:99-114`).

## Runtime paths

`RuntimePaths.from_env` is used from `service.py:427`. The Dockerfile creates `var/outputs`, `uploads`, `projects`, `reports`, and `cache`; projects/uploads/outputs are local JSON/file stores, not a database/object store.

## Production delivery

`.github/workflows/deploy-production.yml` deploys every commit pushed to `main` and also supports manual dispatch. It connects with a dedicated restricted SSH key and requests deployment of the exact triggering commit. The root-owned server command is sourced from `deploy/production-deploy.sh`: it serializes deployments with a file lock, verifies that the requested commit belongs to `origin/main`, rebuilds the stack with Docker Compose v2 inside Dockge, checks both loopback services, and rolls back to the previous commit when deployment or health validation fails. Repository secrets contain the host, user, private deployment key, and pinned SSH host key; `.env` and the named runtime volume remain server-local.

## Risks

- Compose binds frontend port `8080` and backend port `8000` to host loopback only. A host reverse proxy can reach them without exposing either application port publicly.
- There is no authentication, authorization, tenant isolation, rate limiting, database migration, backup, retention, observability stack, or worker queue evidenced by repository configuration.
- Plugin configuration/state may be persisted in a location different from copied source config (`service.py:449-453` resolves it under runtime root), requiring runtime inspection to confirm enabled state.
