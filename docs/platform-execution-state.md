# Platform execution ledger

Approved: `docs/platform-design.md`; English-only product; original core remains unchanged. User authorized implementation.

Implementation: English public site with public HTML prerendering; project/data/map/table/history/result workbench; admin roles, MFA/session enforcement, first-owner bootstrap, per-user quotas, typed revisioned settings, cancellation and audit; private S3/local storage with profiles and pre-transfer object journals; actual plan preview and 69 computation capabilities through upstream planner; vector/raster artifacts. Discovery snapshot and all 102 installed capability dispositions recorded in `docs/core-capability-matrix.json`.

Verification: public API/unit/real PostgreSQL ownership, revisions, quotas, recovery and worker tests pass; spawned actual-core multilayer nearest-neighbor and raster NDVI workflows pass using a static test LLM provider; frontend component tests, lint, production build and desktop/mobile Chromium inspection pass. Both image builds succeeded; final updated image verification recorded in release evidence. No claim of live provider, ParsPack or public IdP verification.

Remaining release inputs: actual ParsPack endpoint/bucket/server secrets; authorized Coolify access; public DNS/TLS and identity/MFA setup; external MCP client interoperability, capacity and practiced DB/object backup/restore. Broader upstream frontend/connector parity and richer CMS/plugin controls remain outside this implemented safe-computation slice. Details in `docs/platform-release.md`.

Ruling: independent frontend/admin/storage implementation used subagents under the subagent-driven-development skill to avoid ownership conflicts; root handled integration, core execution, deployment and verification. Original native-only program note is superseded by this execution ruling. All changes remain uncommitted; no remote rollout.

Preserve existing changes in backend/plugins/spatial_query_filter.py and backend/tests/test_spatial_query_filter.py. Adjacent core checkout has pre-existing untracked benchmarks/. No commits, pushes or deployment performed. Core checkout unchanged.
