# S3Geo upstream 0.8.0 workbench adapter

Approved scope: implement host adapter and remaining local acceptance; do not edit the core checkout or deploy/push/merge/change production. UI English. Preserve user edits in legacy backend.

## Design and ruling
Use the verified immutable upstream dist, with a separate host bootstrap loaded before mount. Same-origin `/api/spatial` uses S3Geo's existing session, CSRF, ownership, storage and durable queue. Never instantiate a shared raw core service or pass browser paths into core. Existing allowlisted stateless computation executor remains the only execution path; its private job workspace does not claim to be an OS sandbox. Global plugin/config/weights/provider writes and external IO remain server-denied. Existing five workbench tools remain intact. Bootstrap displays a small English session notice with a separate sign-in window so draft/result remain mounted; streaming sink downloads through the authenticated host without loading large files into a Blob. No core UI edits.

Task 1 acceptance is split: upstream provenance is verified and may be consumed for local integration; production acceptance remains pending until host tests pass. Pin verified package/artifact locally during implementation; no deployment implication.

## Steps and verification
1. RED gateway tests: real DB/session/CSRF, projection of project/upload/preview/download, cross-owner denial, raw/global/config/connector policy, query schema and idempotent queue bridge, history/output, session expiry. Add execution context tests for trusted IDs and private paths. Observe failures before code.
2. Implement shared dataset upload operation (existing logic), typed execution context, gateway projections and bounded query wait using existing jobs; recheck identity after wait. Persist job IDs/results and map versions via immutable stored metadata. Never replay a mutation on auth error.
3. RED artifact tests: checksum/version/commit/manifest/member validation; implement immutable frontend lock and verified wheel/artifact fetch; preserve current build until tests verify integration. Pin runtime reported package version.
4. Bootstrap/shell and separate live image/config: original dist unchanged; authenticated bootstrap, CSRF hook, safe auth notice and browser streaming sink, no service secret. Browser desktop/mobile against actual host API, two users, upload/preview/history/download; expiry/CSRF/global denials. Tests may use local issuer/provider fixture, clearly identified.
5. Regression on isolated UTF-8 PostgreSQL, package 0.8.0 and actual artifacts. Real ParsPack/provider probes only if existing authorized configuration is available; record not_run otherwise, never bypass email verification or invent results. Review security and code independently; fix findings with RED/GREEN.
6. Record exact pass/fail/not_run, remaining SMTP/provider/operator actions and acceptance limitations; leave production untouched.

Model token reservation/settlement, ACL sharing and new per-context sandbox supervisor remain their separately planned tasks; this adapter must not silently enable unmetered natural-language execution. Until model quota path is available, planned execution is denied in this gateway, with an explicit English error. Deterministic operations use the existing safe executor. Missing upstream capabilities receive honest policy/unsupported responses, never fabricated success.
