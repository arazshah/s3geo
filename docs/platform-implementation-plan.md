# Integrated platform implementation plan

**Goal:** Deliver the approved English S3Geo product without modifying Smart Spatial System.
**Spec:** `docs/platform-design.md` (approved by user).
**Architecture:** Pinned upstream wheel, product-owned APIs, isolated workers, private S3 and shared live/MCP resources. Preserve existing user edits. No deployment until local/staging evidence exists.

## Execution and acceptance

Implement in the current repository, preserving the existing branch and unrelated edits. Use native execution and behavior tests before implementation. This is a staged program; later subsystem plans are refined after discovery rather than inventing unsupported core interfaces.

### Discovery slice — core contract snapshot

Files: create `deploy/core_contract.py`, `tests/test_core_contract.py`.
Interface: `inspect_checkout(root: Path, expected_commit: str) -> dict`.
- [ ] Write tests for exact checkout revision, mismatched revision, package version, frontend presence and missing checkout; verify failure.
- [ ] Implement read-only Git and AST-based inspection without importing or installing the checkout.
- [ ] Run targeted tests; save pinned-core evidence to `docs/core-contract-snapshot.json`.
- [ ] Record unsupported discovery inputs explicitly; do not claim installed capability availability from source alone.

### Identity and control foundation

Create a separate detailed plan covering product roles, privileged session enforcement, first-owner bootstrap, typed settings revisions, audit and concurrent-edit checks before changing auth. Test member/PAT denial, owner protection, stale revisions and CSRF. Security review required.

### Storage and execution

Plan storage profiles and adapter contracts, reservations/upload finalization, durable artifacts and configuration snapshots. Test missing objects, interrupted transfers, quota races, profile migration and two-user isolation. Verify ParsPack behavior using an isolated test prefix when deployment credentials are available.

### Website and live

Implement approved English visual system and public pages, then adapt upstream workbench against product-owned endpoints. Test real project/data/analysis/result journeys and responsive keyboard behavior. Preserve upstream attribution. No duplicate GIS implementation.

### Admin completion and MCP

Connect each admin section to typed service controls, effective revisions and audits. Translate core handles to owned product resources. Verify shared results across live/MCP, scope denial and two real client flows.

### Release

Verify images, OAuth callbacks, DNS/TLS, capacity and coordinated DB/object restore. Record production inputs and rollout/rollback procedure without modifying unrelated Coolify services.

## Review focus

- Local upstream checkout may differ from the pinned commit: reject mismatch in contract snapshot.
- Source catalog does not prove dependencies loaded: report runtime availability as unverified.
- Existing global core state must not cross users: isolate configuration and execution context.
- Admin settings must reflect actual application: distinguish desired/effective revisions.
- S3 profile changes must preserve previous artifact access: retain immutable profile references.
