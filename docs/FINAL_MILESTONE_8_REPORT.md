# Final Milestone 8 backend handoff

NOCTA backend implementation and controlled local integration are complete. Deployment
configuration is prepared. Public production infrastructure/security/legal approval
remain gated as listed below. No frontend or React work has been started.

## A. Repository

Starting branch: feat/milestone-7-moderation-security. Exact local and remote starting
commit: fe886862bf4a70ee261bc488f85c830df68145f4. The working tree was clean.
Delivery branch: feat/milestone-8-production-readiness, created directly from that
commit. The implementation commit containing this report is identified in the chat
handoff and remote branch; its own hash cannot be embedded self-referentially here.
No main/historical milestone branch is merged or overwritten. Remote refs are
compared before/after push; working-tree cleanliness is checked in the final handoff.

Git native read access works. GitHub REST/GraphQL PR and Actions requests return
Forbidden; remote PR/run status is unverified, not passed. Local exact CI commands
are exercised instead. No PR merge is performed automatically.

No Python dependencies were added or repinned. The release base changes from
Bookworm to a digest-pinned Python3.12 Debian13 image with signed distribution
FFmpeg/Bubblewrap/util-linux/OpenSSL packages. The CI stage additionally supplies
system Python for isolation regression and GNU time for measured CPU/RSS. Production
PostgreSQL/Nginx defaults use inspected image digests; retain the reviewed release
image digest rather than assume future apt rebuilds are byte-identical.

## B. Integration audit and fixes

Reviewed accounts/authentication/session/challenges/privacy; catalog/publication/
credits/libraries; playlists/collaboration/revisions; uploads/versions/quotas/jobs/
cleanup/storage; playback/tickets/Range; search/discovery/credits; social/counts/feed/
notifications; reports/cases/copyright/enforcement/appeals/staff/audit; deployment/
settings/logging/health/CI. INTEGRATION_AUDIT.md prioritizes findings and resolutions.

Concrete changes:

- Separate DB owner/migration, application runtime and read-only backup identities;
  runtime cannot create schemas/tables, inherit roles, own tables or rewrite audits.
- Implement coordinated encrypted DB/private-media snapshots, archive/integrity checks,
  empty-target restore and mandatory post-restore credential invalidation.
- Replace seed-returning API MFA enrollment with audited, exclusive mode0600 offline
  provisioning; API only verifies the existing device/code/password. No password-only
  reset/replacement is added. Independent recovery remains enforced.
- Add exact browser idempotency-header support and exposed Range/request-ID metadata.
- Use non-key case locks and case→report withdrawal ordering, preserving related FK
  audit insertion and revision conflict semantics without overwriting history.
- Prepare actual production Compose/TLS Nginx/Gunicorn logging, release initialization,
  private networks, explicit limits, health and strict host/runtime preflights.
- Add private aggregate operational checks, configurable alert conditions and tested
  failure-status handling; no unconfigured alert provider is represented as live.
- Add queue/audit ordered PostgreSQL indexes aligned with actual staff access paths;
  representative plans show their use. No unrelated module rewrite or new service.
- Freeze a reproducibly generated strict OpenAPI artifact/reference and provide the
  full React/backend-player/security integration guide. Keep all126 existing methods.

Real end-to-end tests cover workflows A–G: registration/email verification/JWT/profile/
artist credit→upload→separate worker→waveform→publication→search; playlists/order/
collaboration/privacy; ticket/Range/elapsed qualified playback/popularity; follow/
like/repost/comment/feed/notifications/counts; formal copyright review/quarantine/
existing-ticket denial/evidence/independent appeal restoration; suspension/revoked
sessions/login/refresh/restricted review access/fresh-login restoration; and failed
replacement preserving old playable bytes. They use PostgreSQL, actual tokens,
private files and real decoding, not a documentation-only scenario list.

## C. Deployment and configuration

The initial supported topology is single-host Nginx→Gunicorn/PostgreSQL with a
separate PostgreSQL-queue audio worker and private durable filesystem. No Redis,
Kubernetes, search cluster, object-storage adapter, CDN or external transport is
introduced. Production Compose keeps DB/upstreams unexposed, worker on the internal
network, UID1000 applications, read-only roots, cap-drop ALL/no-new-privileges,
scoped seccomp, bounded tmpfs and configured CPU/memory budgets. Nginx media/static
mounts are read-only. Migrations/cache/static/group initialization are one-off release
operations, not concurrent web startup.

A disposable full production-Compose test starts the actual DB, uses dedicated roles,
applies migrations/static/cache setup, starts web/worker/Nginx, passes restricted-role
release validation and verifies locally trusted TLS liveness/readiness. It cleans
only its unique project. A quoting error in initial tmpfs YAML was caught by this
actual startup and corrected; static rendering alone was not treated as proof.

Runtime/configuration inventory is generated from declarations, never secret values.
Templates intentionally leave production secrets/host/mail fields blank. Explicit
production module prevents a Compose fallback into development. Critical release
checks validate SMTP/TLS/sender/JWT configuration, trusted ingress/storage and runtime
privileges. HSTS/subdomains/preload are opt-in after real domain/TLS verification.
The documented101MiB ingress cap matches default100MiB uploads; changing limits
requires deliberate coordinated ingress/temp/memory capacity review.

Resources are initial safety budgets, not production sizing evidence. Single-host
media/DB capacity, concurrency, disk exhaustion, backups and incident ownership are
explicit operational constraints. Media/ready versions/evidence are not sacrificed
to clear disk or queue alerts. See PRODUCTION_DEPLOYMENT.md and CONFIGURATION_INVENTORY.md.

## D. Database, backup and recovery

DB provisioning refuses unsafe existing ownership/privileged roles; initialization
requires new dedicated identities and supplied protected password bindings. Runtime
gets application DML/sequence use, but no superuser/createdb/createrole/replication/
bypass-role attributes, inherited role membership, schema creation or table ownership.
Audit tables separately revoke UPDATE/DELETE/TRUNCATE/TRIGGER, retaining append-only
triggers. Backup gets SELECT, including sequences, but cannot mutate source rows or
advance sequences. Owner/migration and restore authority remain separately controlled.

Actual isolated drill: migrate as owner, run application/catalog/audio/moderation
under runtime, export under backup, encrypt using OpenSSL CMS AES-256-GCM, verify
SHA256 manifests/pg_restore listing/archive shape, restore into an empty owner-managed
DB and media root, reapply grants and verify access/relationships/media/evidence.
Runtime DDL/audit rewriting and backup writes/nextval are rejected on real PostgreSQL.
Corrupted encrypted artifacts are rejected before restore.

Verified restored state includes account/profile/password login, playlist membership/
order, track/current MediaVersion, file checksum, waveform, held Evidence and audit
history. Restore policy preserves authentication history but invalidates validity:
API versions advance/AuthSessions revoke, Django admin sessions delete, email challenges
consume and cached step-up proofs clear. A recovery audit appends. Old credentials
are never reopened; staff need fresh verification. Source and target remain isolated.

Coordination stops only previously running web/worker writers and restores their
running state; operators must stop scheduled/manual writers too. Other DB clients
cause backup refusal. This is planned downtime, not a distributed snapshot/PITR system.
Files are private; no secrets are copied into public configuration. Retain matching
release/config and secret-manager recovery state separately. Encryption-origin trust,
off-host custody and backup schedules are explicitly external configuration.
Default retention deletes nothing; approved count rotation requires confirmation,
keeps at least two complete backups and never releases source evidence holds.

Proposed RPO24h/RTO4h are planning targets only. Synthetic local restore success does
not establish production data volume, network transfer, staffing or real RPO/RTO.
See DATABASE_OPERATIONS.md, BACKUP_AND_RESTORE.md and DISASTER_RECOVERY.md.

## E. Security and actual host limitations

Existing authentication/object privacy/media authorization/worker isolation/moderation/
MFA/audit protections remain. New controls close operational privilege/recovery/logging
and enrollment gaps. No test or decoder assertion is skipped/weakened for convenience.
Existing MFA enrollment assertions were strengthened for the explicit no-seed API rule.

Actual Nginx production config passes locally verified certificate chain/hostname,
upload→separate worker, full/HEAD/206 closed/open/suffix/sequential seeking, invalid416,
If-Range, private no-store, session/ticket expiry/revocation, quarantine/suspension
and restoration, direct internal URI denial, and token-string absence in ingress/
upstream logs. No public production certificate/domain/SMTP delivery was supplied or
verified. Additional proxy/provider logging must be reviewed before launch.

Native FFmpeg and new image match7.1.5-0+deb13u1. Native Python3.12.14 and image3.12.16
are recorded, not claimed identical. Official FFmpeg mirror release/7.1/RELEASE
reports7.1.5; branch f9db090b14c255a8f1c5f8f41a4c92b723228763 and tag refs were read.
Detailed ffmpeg.org/Debian security pages were policy-denied; external current advisory
review remains a release gate. Signed package verification/checksums/TLS stay enabled.
All seven supported source formats, MP3 output/metadata/waveform and filesystem/
environment/network isolation are tested in the maintained image.

The managed local Docker host does not prove AppArmor or actual per-container cgroup
limits: visible parent values were32GiB/four CPUs while worker configuration requested
768MiB/one CPU. The strict preflight compares effective bounds to requested values
and fails that gate, rather than accepting any finite parent cgroup. Decoder namespaces,
read-only root/capabilities/seccomp and prlimit checks work locally. Real host MAC and
effective cgroup enforcement remain mandatory before production; no privileged or
unconfined workaround is supplied. CI retains its scoped AppArmor profile, but remote
Actions enforcement remains unverified because GitHub API access is Forbidden.

Evidence is still conservatively retained after case/appeal resolution. Legal retention,
release/erasure, secure supplemental claimant contact and statutory wording were not
supplied: explicitly external approval, not invented deletion timelines/counter-notices.
This is an implementation/operations review, not independent penetration testing,
legal compliance, security certification or a complete production deployment.

## F. Operations and monitoring

Public probes retain generic process/DB/media semantics. Private operations_status
reports job/queue/lease/heartbeat, free capacity, upload/moderation/copyright/restriction/
quota/statistics aggregates and backup status, with configurable alerts/nonzero checks.
No usernames/contact/claims/tokens/media keys appear as public metrics or labels.
Safe app logs add static operation names for status/latency/auth/stream failure analysis;
Nginx/Gunicorn cannot write query credentials through ordinary access/error output.

Runbooks cover DB outage, storage pressure, stale queue/leases/decoder failure,
backup/restart failure, moderation backlog, abuse/auth spikes, audit incidents and
staff device loss. Operational timer, alert provider, off-host backup account,
contacts and incident ownership must be configured; no real alerts are claimed live.
Evidence growth/privacy and release approval remain a separate human/legal gate.

## G. API and future React handoff

Baseline and final generated inventories contain126 operations each, with no removed
or added method/path. Authentication schemes, request/response bounds, multipart,
paging/filter/order, shared errors/headers and media/ticket behavior are exported
from actual code to docs/openapi.json. Strict regeneration and committed-reference
drift checks run in the backend checker and CI. The inventory is generated, not
manually maintained stale JSON. Compatibility changes: offline-only OTP provisioning,
explicit safe proxy/log/CORS metadata and HSTS opt-in; verification/JWT product routes
remain. Detailed frontend guide covers all requested28 areas, complete representative
requests/responses and native-player seeking/authorization/analytics.

Browser strategy follows actual JSON bearer architecture: memory tokens, serialized
rotating refresh, explicit logout/revocation, XSS precautions and no universal
localStorage recommendation. A persistent secure-cookie BFF is not implemented or
misrepresented. Audio element uses returned short-lived ticket URL; renew only after
live authorization, preserve position appropriately, never log ticket URLs, and treat
Range/404/401/current policy as authoritative. No React components/design are included.

## H. Verification and performance

Untouched M7 baseline: initial422 passed/1 decoder-dependent Range fixture failure;
unchanged repeat423 passed/0 failed/0 skipped in60.26s. Hardened baseline423 passed
in72.58s plus real decoder preflight; actual Nginx baseline passed. A bounded diagnostic
with30 encodes each WAV/FLAC/Ogg/Opus passed but did not establish the transient cause.
No baseline assertion was changed to hide it.

Final native **435 passed,0 failed,0 skipped in71.77s**. It includes all423 previous
cases, full workflows, operations/archive/CORS/MFA/recovery tests, plus PostgreSQL
concurrent enforcement expiry and expired-job recovery. Existing quota, replacement/
lease fencing, playlist ordering, follow/like/repost/comment/notification and case/
duplicate-report concurrency tests remain. Additive upgrade regressions preserve
prior account/catalog/media/social/moderation rows/history. Strict schema/reference,
Ruff/formatting, DB checks, migration drift and whitespace checks pass.

Final hardened **435 passed,0 failed,0 skipped in81.71s**, plus actual decoder
preflight. The exact expanded CI harness also passed encrypted restore, read-only
backup-role denials, production TLS media/logging checks and bounded performance.
The shared-namespace harness initially could
not reach a host-loopback published Nginx port; it now shares the disposable service
network and passes end to end. No checks were silently made optional. The Docker
socket/CLI exists only in the verification harness, never in production web/worker.

Measured host metadata test:500 synthetic tracks,180 requests, concurrency4, one
Gunicorn worker, zero errors,36.129 requests/s, p50=111.101ms,p95=165.952ms,
p99=185.194ms, GNU-time process-family CPU3.08s/maxRSS73,400,320bytes including startup/
shutdown. This is local metadata evidence, not production capacity or audio throughput.
The DB statistics are a post-run cumulative snapshot, not a database CPU profile.
The final container measurement was37.930 requests/s, p95=149.850ms,p99=160.665ms,
zero errors, process-family CPU3.53s/maxRSS77,938,688bytes. The container artifact is
also retained in docs/validation/container-performance.json.
A real one-second synthetic audio job drained the queue1→0 in0.2747s in the final
recovery drill; this is functional local timing, not worker throughput capacity.
Actual queue/processing details are included in the recovery drill output; the metadata load itself deliberately has no queued jobs.

Representative rollback-only PostgreSQL plans cover3,000 tracks plus feeds,
notifications,1,000 playlist items/cases/audit rows, upload sessions and job claims.
Natural plans use moderation_queue_order/moderation_case_history and relevant existing
FK/feed/notification/recent indexes. Some small-data queries naturally scan; the
forced text-index diagnostic is separate and is not claimed natural index use.
Reports are in docs/validation and reproducible commands/CI artifacts. No independent
load, production throughput, soak, deployment-security or RPO/RTO certification.

Exact commands (from /workspace/NOCTA, trusted native context for nested Bubblewrap):

```sh
UV_CACHE_DIR=/workspace/.cache/uv uv run --frozen python scripts/check_backend.py
UV_CACHE_DIR=/workspace/.cache/uv uv run --frozen python scripts/verify_recovery.py
UV_CACHE_DIR=/workspace/.cache/uv uv run --frozen python scripts/verify_media_http.py --tls
UV_CACHE_DIR=/workspace/.cache/uv uv run --frozen python scripts/validate_deployment_files.py
UV_CACHE_DIR=/workspace/.cache/uv uv run --frozen python scripts/verify_deployment.py --local-drill
UV_CACHE_DIR=/workspace/.cache/uv uv run --frozen python scripts/export_openapi.py
UV_CACHE_DIR=/workspace/.cache/uv uv run --frozen python scripts/export_api_reference.py --check
UV_CACHE_DIR=/workspace/.cache/uv uv run --frozen python scripts/configuration_reference.py
NOCTA_TIME_BINARY=/workspace/.cache/tools/time UV_CACHE_DIR=/workspace/.cache/uv uv run --frozen python scripts/verify_performance.py --output /workspace/nocta-onboarding/m8-performance.json --plans /workspace/nocta-onboarding/m8-query-plans.json
docker build --target production --secret id=proxy_ca,src=/etc/ssl/certs/ca-certificates.crt -t nocta-m8-production .
docker build --target ci --secret id=proxy_ca,src=/etc/ssl/certs/ca-certificates.crt -t nocta-m8-ci .
NOCTA_POSTGRES_CONTAINER=nocta-db-1 NOCTA_CI_IMAGE=nocta-m8-ci bash scripts/ci_integration.sh
git diff --check
```

GNU time was copied from the signed-package-built CI image for the local measurement;
no signature/TLS/checksum bypass was used. CI runs its installed GNU time directly.
Native tests and container pytest are serialized because both use test_nocta;
other drills use unique scratch databases and clean only their own resources.
Logs under /workspace/nocta-onboarding/m8-* retain exact controlled-run evidence.

## I. Final readiness and outstanding owners

- Backend implementation complete; all previous applications integrated.
- Controlled local verification complete; exact final result below.
- Reproducible release/configuration/role/recovery tooling prepared and locally exercised.
- Real production domain/TLS/SMTP/DB TLS/secret provisioning/media sizing/off-host backups/
  alerting/host AppArmor/effective cgroups/remote CI remain deployment configuration gates.
- Legal complaint/privacy/evidence release/retention and independent staff/incident
  ceremonies require named human approval/operation. No approval is fabricated.
- Proposed RPO/RTO and local performance are not production guarantees.
- React/frontend not started. Stop after this backend handoff.

PRODUCTION_RELEASE_CHECKLIST.md separates implemented verification, deployment inputs
and external human/legal approval with owners/prerequisites. This report does not
certify NOCTA for production merely because local tests pass.

## Changed files

- `.env.example`
- `.github/workflows/backend.yml`
- `Dockerfile`
- `README.md`
- `apps/accounts/management/commands/invalidate_restored_sessions.py`
- `apps/audio/management/commands/operations_status.py`
- `apps/moderation/api.py`
- `apps/moderation/management/commands/enroll_staff_mfa.py`
- `apps/moderation/migrations/0006_auditevent_moderation_case_history_and_more.py`
- `apps/moderation/models.py`
- `apps/moderation/services.py`
- `deploy/backup.env.example`
- `deploy/compose.apparmor.yaml`
- `deploy/compose.production.yaml`
- `deploy/deployment.env.example`
- `deploy/gunicorn.conf.py`
- `deploy/nginx.production.conf`
- `deploy/nginx.upstream.conf`
- `deploy/runtime.env.example`
- `docs/API_SPECIFICATION.md`
- `docs/BACKUP_AND_RESTORE.md`
- `docs/CONFIGURATION_INVENTORY.md`
- `docs/DATABASE_DESIGN.md`
- `docs/DATABASE_OPERATIONS.md`
- `docs/DEVELOPMENT.md`
- `docs/DEVELOPMENT_ROADMAP.md`
- `docs/DISASTER_RECOVERY.md`
- `docs/EVIDENCE_RETENTION.md`
- `docs/FINAL_API_REFERENCE.md`
- `docs/FINAL_MILESTONE_8_REPORT.md`
- `docs/FINAL_SYSTEM_ARCHITECTURE.md`
- `docs/INTEGRATION_AUDIT.md`
- `docs/MODERATION_API.md`
- `docs/OBSERVABILITY.md`
- `docs/OPERATIONS_RUNBOOK.md`
- `docs/PRODUCTION_CONFIGURATION.md`
- `docs/PRODUCTION_DEPLOYMENT.md`
- `docs/PRODUCTION_RELEASE_CHECKLIST.md`
- `docs/REACT_INTEGRATION_GUIDE.md`
- `docs/SECURITY_ASSESSMENT.md`
- `docs/SECURITY_HARDENING.md`
- `docs/STAFF_ONBOARDING.md`
- `docs/STAFF_SECURITY.md`
- `docs/openapi.json`
- `docs/validation/container-performance.json`
- `docs/validation/deployment.json`
- `docs/validation/local-performance.json`
- `docs/validation/query-plan-summary.json`
- `docs/validation/recovery.json`
- `docs/validation/runtime-versions.json`
- `nocta/observability.py`
- `nocta/operations/backup.py`
- `nocta/operations/database.py`
- `nocta/operations/metrics.py`
- `nocta/schema.py`
- `nocta/settings/base.py`
- `nocta/settings/production.py`
- `scripts/backup_restore.py`
- `scripts/check_backend.py`
- `scripts/check_production.py`
- `scripts/ci_integration.sh`
- `scripts/configuration_reference.py`
- `scripts/coordinated_backup.py`
- `scripts/deployment_preflight.py`
- `scripts/export_api_reference.py`
- `scripts/export_openapi.py`
- `scripts/healthcheck.py`
- `scripts/provision_database.py`
- `scripts/validate_deployment_files.py`
- `scripts/verify_deployment.py`
- `scripts/verify_media_http.py`
- `scripts/verify_performance.py`
- `scripts/verify_recovery.py`
- `scripts/verify_search_plans.py`
- `tests/test_final_workflows.py`
- `tests/test_moderation_security.py`
- `tests/test_operations.py`
