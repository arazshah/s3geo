# CI release specification and plan
After a push/merge to main, existing backend/frontend validation must pass before publishing API and frontend images to GHCR using the immutable commit SHA. A serialized release job updates only S3Geo's image tag and requests its Coolify deployment. No production builds, SSH, unrelated resources, or volume removal. Preserve existing source-build compose for development; production uses compose.release.yaml. Registry credentials and a Coolify token stay in GitHub secrets. Validate workflow and compose, review security, then merge and observe the release.

Production PostgreSQL image is mirrored by CI to ghcr.io/arazshah/s3geo-postgres:17.7-alpine to bypass the server's timing-out Docker Hub mirror. Only the two S3Geo database services change image source; no database version, volume, or server Docker configuration changes.

Identity compatibility fix: production host lacks x86-64-v2. Retain Keycloak 26.5.7 distribution but run it on Temurin Java21 Ubuntu Jammy rather than UBI9 glibc. Publish a dedicated identity image through the same tested release pipeline.

Production CPU verification found NumPy2.5.5 wheel requires X86_V2, unavailable on this host. Pin NumPy2.2.6 and smoke-import NumPy/Shapely/GeoPandas during image build. Verify upload and MCP worker calculation on production after release; CI hardware alone cannot prove compatibility with the production CPU.

Live MCP test with user-provided 238-MultiPolygon GeoJSON reproduced worker exit1 before executor. Root cause: worker is legitimately PID1 in Docker; child mistakenly treats PPID1 as orphan. Pass expected parent PID into child and compare it after setting parent-death signal. Preserve parent-death kill behavior without rejecting container PID1.
