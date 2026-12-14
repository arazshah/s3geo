# Deployment operation: 2026-12-12 (Asia/Tehran)

This operation is authorized by the owner. It changes only the existing S3Geo Coolify application and its S3Geo identity realm. Original Smart Spatial System source and unrelated applications remain unchanged.

- Product changes merged through PR #23; release commit `8071921b39cd01d54ce19662f883343078b59614`.
- PR CI passed backend, frontend and image checks after retrying a Docker Hub authentication service HTTP 500. Production image publication/deployment is being verified separately.
- `live.s3geo.com` added to the existing frontend domain configuration; original site, MCP and identity domains retained.
- ParsPack bucket configured with a new immutable storage profile `parspack-primary-v1`. Credentials are runtime variables in Coolify, excluded from source and build arguments.
- Actual application storage client passed put/get/delete and 128-byte and 9-MiB upload/download checksum tests. Anonymous access to the probe returned HTTP 403. All probe objects were deleted. No pre-existing customer objects were read or deleted.
- Existing Keycloak web client updated with the exact live callback/origin and AMR mapper. Password/OTP authenticator references configured with a one-hour lifetime; existing OTP requirements remain intact.
- Product owner identity `admin` provisioned using the owner-supplied mailbox. Password change and OTP enrollment required at first login. Temporary password delivered through an owner-readable local file outside this repository; no password is included here.
- Username-based sign-in enabled alongside existing email sign-in; user username-edit policy restored after the administrator rename. Email verification remains enabled.
- SMTP is not configured. The owner explicitly deferred SMTP setup, so initial email verification remains a login completion prerequisite.
- One-time post-deploy verification/bootstrap targets only the application's backend container. Its result, live HTTPS/route checks and removal of this temporary command must be confirmed before marking deployment complete.

This file is an operations ledger, not proof that all upstream frontend/connector parity or coordinated backup/restore work is complete. See `platform-release.md` for those separate limitations.

## Administrator reauthentication follow-up

The admin recovery link must request a fresh OIDC authentication rather than reuse an old SSO session without an OTP reference. Add `prompt=login` and `max_age=0` only for validated `/admin` return paths. Preserve normal account/workspace SSO and PKCE. First add a redirect-level failing regression test, then apply the route change and request security review before committing. This does not bypass email verification or enroll OTP on the owner's behalf.

Now that the live hostname has valid HTTPS, public workbench entry links should target `https://live.s3geo.com/`. Preserve the same-origin `/workspace` route as a fallback. Validate the public navigation regression before and after the link change.
