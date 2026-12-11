# S3Geo integrated platform — proposed design

Date: 2026-12-11. Status: design for review, not implementation authorization. Supersedes the bilingual scope in `platform-evolution-proposal.fa.md`. Product interfaces and new public content are English only. Persian is not part of this release.

## Intent and repository ownership

Smart Spatial System is the authoritative geospatial engine: https://github.com/arazshah/smart_spatial_system. S3Geo is the integrated product around it, centered on s3geo.com. MCP is one access channel, alongside the full browser workbench and the Python package.

All product changes belong in the s3geo repository: public website, adapted workbench, account and authorization, data ownership, S3 storage, execution adapters, public MCP gateway, administration, deployment and operational documentation. No source changes, commits, dependency edits, generated configuration, or runtime data are to be written into the original core checkout. Do not copy its algorithms into s3geo or monkey-patch the installed package. If a necessary core contract is absent, document the gap and propose a separate upstream change before modifying the core.

The upstream workbench is the source of the functional inventory and interaction flows. Product-specific frontend adaptation may be vendored into s3geo with upstream commit attribution and applicable license notices. This does not transfer ownership of the engine or create another engine fork. Avoid maintaining the legacy s3geo workbench and the adapted workbench as two competing products.

## Verified evidence and limitations

- `git ls-remote` returned upstream default HEAD `302759b052032b92ba1db69ed7941cf132a69b1c`, matching s3geo's `core.lock.json` (version 0.7.0). A separate temporary shallow clone of that commit was inspected; the user's core checkout was not changed.
- The adjacent local core checkout is at `661b6b18718527421a896f7ffdf0fa7daabadc1d`, with an existing untracked `benchmarks/` directory. Its newer behavior must not be attributed to the pinned release without comparison.
- The pinned release exposes `s3geo.query`, registry and planning building blocks, a full React workbench, runtime-directory configuration and plugin configuration overrides. Optional dependencies determine which capabilities actually load.
- Core deployment documentation describes a single-team deployment with a shared key, not per-user SaaS ownership. Its existing settings routes can change shared plugin configuration/state. Some plugin state and weight defaults are relative paths; changing only the runtime directory is insufficient isolation.
- Core MCP artifacts use handles scoped to a deployment and its shared credentials. Those handles are not equivalent to product resources authorized for a particular user. Product ownership must wrap all retrieval and execution paths.
- s3geo already installs a locked upstream wheel via `deploy/fetch-core.py`; its public worker runs bounded child processes. Its adapter currently exposes four single-GeoJSON operations.
- `Principal` currently contains user identity and analysis scopes, but no administrative permission model. The users table has disable state but no role model, and no product admin routes were found. Existing audit records do not capture settings versions or before/after changes.
- Existing storage uses local tenant directories; product S3 settings and adapter are absent in the reviewed paths. Product configuration is primarily environment-based. The current public interface and some backend messages are Persian.
- These are source/repository observations. No fresh claims about passing production OAuth, S3 compatibility, DNS/TLS, restore or capacity are made. The previous browser check could not resolve live.s3geo.com.

## Integration options and proposed decision

1. **Private core HTTP service behind the product gateway.** Reuses API routes, but translating ownership into a shared mutable runtime complicates tenant isolation and adds another service boundary.
2. **Pinned package inside product-managed execution workers — recommended.** Uses existing Python entry points with validated resource inputs and isolated runtime/configuration. Fits the current worker and keeps product state in s3geo.

Use option 2 as the normal analysis path. A narrow private HTTP adapter may be used for a documented workflow that cannot reasonably use the package interface. Never expose the original shared-key API directly or ship its shared key to browsers. No arbitrary Python, shell, SQL or YAML execution is added to the admin panel.

## Product surfaces

| Surface | Responsibility |
|---|---|
| s3geo.com | Product overview; package, capability and connector catalog; use cases; verified case studies; documentation; getting started |
| live.s3geo.com | Projects, private data library, maps, queries, plan preview, progress, history, tables, reports and downloads |
| s3geo.com/admin | Proposed admin location, protected by server-side permissions and a privileged browser session |
| mcp.s3geo.com | Human-facing connection instructions; `/mcp` remains the protocol endpoint |
| Existing identity service | OIDC login and SSO, credentials and MFA; exact hostname retained from deployment configuration |
| Product API and workers | Shared ownership, policies, job and artifact contracts for live and MCP |

Use separate public-site and workbench builds with shared branding and API contracts. Keep admin in a separately loaded frontend bundle. Retain the existing React/Vite/TypeScript foundation for application UI; render or prerender public content for indexing. No framework migration is required merely to change the design. Final route/module names are implementation choices after inventory.

```mermaid
flowchart TD
  Site[Public website] --> Login[Identity / SSO]
  Live[Live workbench] --> API[S3Geo product API]
  Admin[Admin console] --> Control[Admin API / policies]
  MCP[Public MCP gateway] --> API
  API --> DB[(Ownership / resources / jobs)]
  API --> Objects[(Private ParsPack S3)]
  API --> Queue[Persistent job queue]
  Control --> DB
  Queue --> Worker[Isolated product worker]
  Worker --> Core[Pinned Smart Spatial System package]
  Worker --> Objects
```

SSO means the same account, not a parent-domain session cookie. Keep host-only sessions, explicit origins and exact callback allowlists. Add live to the currently limited web-origin configuration; preserve CSRF validation. Identity remains the credential authority. Product permissions are separate and evaluated on every admin request; existing analysis PATs and MCP tokens cannot access admin APIs.

## Core execution boundary

Resolve user-owned dataset IDs into a bounded job workspace. Snapshot approved settings, effective capabilities and core version before dispatch. Materialize approved inputs from S3 locally when required, execute the pinned package, validate/normalize outputs, then persist artifacts and mark success. Persist core version and settings revision with the result for reproducibility.

Each job receives separate runtime, working directory, plugin configuration, weight/state files and explicit input/output roots. Set process environment before constructing core services, not by mutating environment variables in a shared request thread. The adapter limits the capability registry and connectors before execution; model-generated operations must pass the same policy. Artifact handles from core are translated to product resource IDs, never accepted as authorization by themselves.

The current subprocess is a lifecycle boundary, not a complete filesystem/network sandbox. Pure computation uses bounded job workers. File/network/database capabilities require an enforcement boundary that cannot inspect other tenants' mounted data or reach unrestricted internal services; use appropriately scoped container jobs or a similarly enforceable worker design where needed. Default gateway denial alone is insufficient if a plugin can access shared storage. Choose the simplest enforceable runtime in phase 0 and prove cross-tenant separation before enabling those capabilities.

Use deterministic workflows as well as validated LLM planning. Do not reimplement GIS logic in the product adapter. Analysis and reporting receive explicit English language options where supported. Unsupported localized core output is recorded as a compatibility gap; do not silently translate machine fields or claim all core reports are English. No global user feedback automatically changes other users' routing weights; proposals require administrator review.

## Private data and S3

Assumption: the operator supplies ParsPack storage and users consume allocated private space; bringing a user's own S3 account is a later feature.

Store ownership, metadata, checksum, state and quota reservations in PostgreSQL. Store originals, versions, previews and results in private S3 objects with server-generated keys. Prefixes organize data but do not grant authorization. Keep a local storage implementation for development and controlled migration. S3 is not a spatial query engine or a replacement for PostGIS.

Upload lifecycle: reserve quota → create a staging upload → transfer → verify actual size/checksum and parse format → finalize resource → release or reconcile reservations on failure. Scope direct-upload grants to unique immutable staging keys and verify completion server-side; a signed PUT does not itself enforce the complete product quota. Test multipart, CORS, signing, Range and addressing against ParsPack before selecting direct uploads; use a backend-mediated fallback where necessary. Signed URLs are temporary bearer access and require an explicit short lifetime; authenticated proxy download is available for stricter access semantics.

Deliver GeoJSON first, then CSV, GeoPackage, zipped Shapefile and GeoTIFF/COG according to parser and preview support. Track stored/readable/previewable/analyzable separately. Large vector and raster previews may need derived tiles or overviews. Include soft delete, retention, failed-upload cleanup, quota reconciliation and coordinated DB/object backup/restore. Migration copies and verifies originals before cutover; no deletion of the old source is implicit.

## Admin information architecture and responsibilities

| Section | Product controls | Boundary / acceptance |
|---|---|---|
| Overview | Service status, worker heartbeat, queue pressure, storage/LLM consumption | Distinguish observed status from configured values; no invented metrics |
| Users & access | Search users, disable/re-enable, assign approved product roles, revoke product sessions/tokens | Identity passwords/MFA remain with IdP; role changes audited; last owner protected |
| Storage & quotas | ParsPack profile, connection test, per-user/default quotas, file-size policy, retention | Never show saved secret values; changing buckets cannot silently orphan existing objects |
| Capabilities & plugins | Installed catalog, availability, public enable policy, validated plugin parameters, diagnostics | Cannot enable an absent dependency; no package installation or core source edit via UI |
| Models & execution | Provider/model selection, secret reference, timeout, concurrency, per-user limits and budgets | Server-side credentials, bounded connectivity tests; effective vs desired state shown |
| Jobs & results | Filter jobs, inspect sanitized failure/trace, cancel, controlled retry, inspect artifact metadata | Real process termination verified; retry is a new tracked attempt with explicit policy |
| MCP & API | Public tool exposure, client instructions, scope policy and rate limits | Core and product policies both apply; changing gateway policy does not rewrite OAuth grants |
| Connectors | Approved source profiles, allowed destinations, database read/write policy | Credentials never returned; network/DB access constrained in execution environment |
| Website & documentation | English product copy, navigation, case studies, notices, controlled publishing | Structured validated content, sanitized rendering and preview; no arbitrary script/template execution |
| Audit & operations | Settings history, role and policy events, deployment/core version, backup status | Actor/action/target/revision/outcome/reason; redact credentials and sensitive payloads |

Settings have typed schemas, an owner, scope (global/per-user/project), defaults, constraints and an application mode: immediate, next job, or deployment required. Inheritance is explicit: global safety limits cannot be weakened by user overrides. UI shows requested and effective revisions; a settings write does not prove a running worker applied it.

Change lifecycle: edit draft → validate → run bounded connection/compatibility test if relevant → show change impact → apply a new revision → audit → confirm application. Concurrent edits use a revision check. Jobs use immutable execution snapshots. Retain rollbackable settings revisions; secret rotation or destructive external effects cannot be undone by restoring an old database record.

Bucket profile changes affect new writes after successful validation. Every artifact retains its storage-profile identifier; old profiles remain readable until a copy-and-verify migration completes. Prevent profile deletion while resources reference it.

Proposed product roles: owner, administrator, operator and member. Owner manages roles and provider credentials; administrator manages content, policies and normal operations without promoting privileged users; operator monitors and controls jobs without secret or role management; member accesses only their own resources. Privileged actions require an authenticated admin web session and MFA assurance verified server-side. Bootstrap the first owner through a one-time operator command/identity mapping, never public signup or a browser-provided flag.

All sections are manageable through the console, but not every infrastructure operation is a live form edit. DNS/TLS, issuer trust, encryption roots, database connection secrets, core version/dependency upgrades and worker-image changes remain validated deployment operations. Console displays status and required rollout rather than pretending those changes are already applied. Product credential fields support secret references or write-only rotation; infrastructure trust-root credentials remain in deployment secret management.

## Visual and interaction design

Concept: a precise spatial analysis instrument. The memorable visual is a real analysis map paired with its evidence, not a generic stock illustration. Public pages use generous spacing and clear narrative; live and admin use denser task-oriented layouts. English only, LTR, responsive, keyboard accessible, visible focus, readable map alternatives and reduced motion.

Proposed tokens for review, not yet replacements for `.planning/design-config.md`: ink `#142F3B`, ocean `#0A6E8A`, deep surface `#183D48`, canvas `#EFF6F8`, paper `#FFFFFF`, muted text `#526A76`; restrained warm color only for selected map features. App typography uses the existing sans-serif stack for continuity; display scale and map composition provide identity. Text/data tables must carry the meaning of map colors.

Public navigation: Product, Capabilities, Use cases, Developers, Docs, Sign in, Open workbench. Hero explains Smart Spatial System; primary path opens live, secondary path shows Python quickstart. MCP has a clearly visible integration entry, not the whole product identity. Capability catalog derives installed availability from the pinned core manifest and distinguishes package features from enabled cloud features.

```text
Public:  [S3Geo] [Product] [Capabilities] [Use cases] [Developers]    [Sign in]
         Ask a spatial question.        [Analysis map + selected result]
         Follow every step.            [Inputs → plan → ranked output]
         [Open workbench] [Use Python]
         Verified workflows | Package quickstart | MCP integration

Live:    [Project selector] [Data library] [History]                 [Account]
         [Layers / sources] [Map and query / preview] [Inspector / result]
                            [Table | Report | Files | Execution trace]

Admin:   [Overview] [Users] [Storage] [Capabilities] [Models] [Jobs] ...
         Storage settings              [Connection status / effective revision]
         Profile / quotas / retention  [Validation and impact preview]
                                       [Review changes] [Apply revision]
```

Screen designs cover public home and capability detail, workbench, data library and dataset detail, result/report view, MCP onboarding, admin overview, storage settings and capability settings. Include loading, empty, permission-denied, expired session, quota exceeded, processing failed, unsaved edits and stale settings revision states. The attached HTML is a nonfunctional visual concept with illustrative data, not a deployed product or a proof that analysis works.

## Delivery phases and gates

| Phase | Deliverable | Exit evidence |
|---|---|---|
| 0 — Contract inventory | Pinned-core capability/route/format matrix; upstream workbench parity; tenancy/runtime feasibility; ParsPack spike | Representative vector, raster and multistep execution feasibility; explicit unsupported gaps; no core modifications |
| 1 — Product specification and design | English IA and content; design tokens; responsive prototypes for site/live/admin/MCP; epic/spec per feature | Reviewable screens and flows, approved design and scoped implementation plans |
| 2 — Control and identity foundation | Roles/admin session, bootstrap owner, admin API, settings revisions/audit, live SSO contracts | Privilege denial, session/CSRF checks, owner protection, concurrent edits and effective-state tests |
| 3 — Data and execution foundation | S3 abstraction, upload lifecycle, private resources, job adapter/settings snapshots and persistence | Two-user isolation, interrupted transfer, quota reconciliation, durable outputs and bounded job termination |
| 4 — Public website | English product pages, Python/developer docs, capability catalog and case studies | Accurate content, indexed public HTML, responsive/accessibility/browser checks |
| 5 — Full live workbench | Adapt upstream frontend flows into s3geo; projects, data library, vector/raster/multilayer analysis, history/results | Approved parity matrix; real upload→plan→execution→map/table/report/download journeys |
| 6 — Complete admin and MCP | Remaining section-specific admin controls, content publishing, connector policies, MCP parity | Each control actually affects its intended service; valid/invalid config and rollback tests; two target MCP clients |
| 7 — Release | English error/report audit, real OIDC, DNS/TLS, migration, monitoring/capacity, backup/restore | Staging evidence and reviewed production rollout; no impact on unrelated Coolify services |

Phase 4 may proceed alongside backend phases after design approval. Admin authorization/settings foundations precede editable service settings; section screens arrive with their real backend, not as empty placeholders. Every capability in the inventory gets a disposition: enabled, disabled by admin, unavailable dependency, or documented integration gap. Broad coverage is an explicit completion matrix, not an unconditional promise that every upstream capability is safe for anonymous public access.

The first integrated release proves the shared route: English website → SSO → project → private S3 upload → real multistep core analysis → durable map/table/file → same project/result through MCP, with an admin able to manage users, quotas, capability exposure and execution settings. Later increments finish the approved workbench and admin matrix. No fixed schedule is justified before phase 0 evidence and sizing.

After architecture/design acceptance, use the project's Spartan epic/spec/plan workflow to generate `.planning/` artifacts; this proposal does not manually replace existing plans. Implement feature slices with TDD where behavior changes, independent code/security review and browser QA. No production code, dependency installation, commit, push or deployment has been performed for this design review.

## Review evidence for this proposal

- Independent builder check found no consequential unanswered question for planning the discovery/design phases; runtime/S3 questions remain explicit phase 0 exit conditions.
- Design critic accepted the conceptual direction after increasing screen-selector touch targets and adding a mobile navigation disclosure. This is concept acceptance, not approval of a complete production UI.
- The public concept was visually inspected in a desktop browser; switching to the admin concept was checked through its accessibility state. Unique element IDs, screen references and English-only prototype content were checked locally. Mobile layouts and real product flows have not yet received browser QA.
- The HTML uses schematic geography and illustrative project content. Administrative save/test buttons intentionally do not call services. User approval of the architecture and visual direction remains pending.
