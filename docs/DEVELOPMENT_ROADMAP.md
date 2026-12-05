# Backend development roadmap

Milestone 0 stops at architecture documentation. **Do not begin Milestone 1 without explicit instruction.** The baseline already implements many features across M1–M8. The milestones below are acceptance/audit gates and incremental gap work, not permission to discard or regenerate existing code. No frontend work belongs to any milestone here.

## Release sequence

First usable private/library release requires M1–M5 plus minimum M7/M8 safety gates: identity, private upload/playback, ordered library, basic search, takedown controls, monitored durable storage and restore. Social features and rich discovery are not prerequisites for a personal library. Public community launch requires M6 plus full M7/M8 gates and approved copyright/privacy policies. Notifications can follow the first release. Direct uploads, HLS, rich taxonomy, analytics and ML remain later optional scope.

Dependency graph:

```mermaid
flowchart LR
    M0[0 Blueprint review] --> M1[1 Foundation]
    M1 --> M2[2 Accounts]
    M2 --> M3[3 Catalog]
    M3 --> M4[4 Audio]
    M4 --> M5[5 Search]
    M3 --> M6[6 Social]
    M4 --> M7[7 Moderation / security]
    M6 --> M7
    M5 --> M8[8 API / production]
    M7 --> M8
```

Security is continuous: M7 consolidates gates; it must not defer permission checks from earlier milestones. M8's baseline operational controls are required for any deployed release.

## Milestone 1 — Django Foundation

- **Scope / baseline:** Audit existing settings split, app boundaries, UUID entities, PostgreSQL connection, API versioning, CI, containers and health. Deliver reproducible development and release commands rather than a second project skeleton.
- **Tasks:** Document Python/uv/FFmpeg/PG pins, frozen install, .env initialization without overwrite, migrate/cache-table release step, separate worker startup, safe dev/prod settings, health semantics and schema command. Decide production migration role and connection budget.
- **Dependencies:** Approved M0 assumptions and access to required registries/PG; no frontend or cloud-provider account needed for local development.
- **Deliverables:** Onboarding/runbook, reviewed settings, clean migrations, CI and baseline OpenAPI artifact.
- **Acceptance:** Fresh prepared environment starts PG/API with no tracked secret; health exercises PostgreSQL; missing required config fails clearly; repeated setup is safe; production DEBUG false and delivery mode enforced.
- **Tests:** Existing foundation tests, frozen dependency install, migration drift, schema validation, settings failure tests, container/startup smoke. Foundation changes should not regress later baseline tests.

## Milestone 2 — Authentication and User Accounts

- **Scope / baseline:** Retain custom UUID User, profile, JWT, reset/verification and deactivation. Audit token-version/session revocation and enumeration behavior.
- **Tasks:** Confirm username normalization, password validators, public/private serializer split, challenge expiry/reuse handling and generic email response. Plan mail outbox/retry without losing durable intent. Document logout-all-sessions semantics; protect staff sessions.
- **Dependencies:** M1, approved identity/email policy; console email sufficient locally; production SMTP configured securely later.
- **Deliverables:** Contract-tested auth/profile endpoints and revocation runbook; no separate UserProfile migration unless required.
- **Acceptance:** Case-insensitive duplicates rejected under race; private profile/email never leaks; reset/logout/deactivation revoke old access+refresh; each challenge works once and only for its purpose.
- **Tests:** Accounts/security suite, refresh race, reused/expired token, inactive user, invalid password, enumeration and SMTP failure paths. Test hashing with production defaults separately from fast test hasher.

## Milestone 3 — Tracks and Playlists

- **Scope / baseline:** Metadata, artists, tags, artwork, ownership, private/public policy, playlist ordering and collaboration already exist.
- **Tasks:** Audit every queryset and mutation; add explicit owner-library playlist access/filter contract; preserve artist attribution without edit rights; standardize visibility/status validation; enforce ready-audio publication once M4 available. Recheck state under locks. Add indexes only with plans.
- **Dependencies:** M2; publication-ready gate completed jointly with M4. Normalized tags/genres and role-based credits deferred.
- **Deliverables:** Metadata/library APIs, permission matrix, playlist revision contract and concurrency evidence.
- **Acceptance:** Defaults private/draft; nonowners cannot mutate; collaborators edit membership only; duplicate membership and positions impossible; stale revision returns 409; public playlist never reveals inaccessible private-track IDs.
- **Tests:** Catalog/security suites, concurrent reorder, privacy change during write, read-only fields, invalid artist IDs/tags/images, soft-delete filtering and owned-library pagination.

## Milestone 4 — Audio Upload, Processing, and Streaming

- **Scope / baseline:** Keep multipart upload, durable jobs, waveform, MP3, lease fencing, tickets and Range routes. Harden isolation and operations before public acceptance.
- **Tasks:** Stage/reserve uploads before expensive work; move probe into isolated job path; bound scratch/PCM memory; verify actual output against reservation; implement backoff, failure codes/operator retry, cleanup scheduling/orphan reconciliation. Integrate Nginx internal delivery and strict publication gate. Object storage adapter/direct-upload sessions are optional extension, not mandatory for private single-host release.
- **Dependencies:** M2/M3, FFmpeg, durable private storage, PG locks, operator capacity/retention decisions.
- **Deliverables:** Full lifecycle implementation/runbook, worker resource policy, private production delivery integration, processing/cleanup metrics, quota reconciliation.
- **Acceptance:** Verified owner uploads only; invalid media never becomes ready; quota cannot race; crash/reclaim cannot publish stale output; MP3/waveform validate; full/open/suffix ranges and HEAD correct; takedown/private/suspension deny next request; direct internal paths unreachable; delete eventually removes physical files.
- **Tests:** Existing audio/edge cases plus real fixture matrix, decoder exploit-shaped inputs, kill/restart, lost lease, disk full, delete-during-processing, actual-byte overshoot, Nginx HTTP integration and repeated cleanup. Record codec/tool versions with fixture results.

## Milestone 5 — Search and Music Discovery

- **Scope / baseline:** Existing list search, genre/tag filters, recent/popular/trending/related and artist/playlist discovery. Start with correctness and query profiling.
- **Tasks:** Define search field/ranking contract; prevent malformed related-seed crashes; ensure ready/public-only discovery; measure query counts/plans. Add full-text/trigram search, GIN indexes or summary aggregates only if needed. Explain seven-day weighted trending; no fabricated listening numbers.
- **Dependencies:** M3/M4 and a representative catalog fixture; ranking abuse policy for public launch.
- **Deliverables:** Documented search/discovery contracts and bounded query plan/load report.
- **Acceptance:** Private/draft/taken-down/deleted/inactive content excluded from hits, counts and related seeds; deterministic tie-breaks; query length/pages bounded; target latency measured against named workload.
- **Tests:** Catalog/community/edge cases, zero-results search, Unicode and long queries, stale visibility, malformed UUID seed, ranking fixtures and query-count regressions. Full-text accent/language tests only if that feature is implemented.

## Milestone 6 — Social Features

- **Scope / baseline:** Likes/reposts/follows/comments/activity feeds and personal saved lists already exist. Notifications are proposed full-platform extension.
- **Tasks:** Audit idempotent writes, self-follow constraint, comment timing, private actor behavior, social spam limits and projection consistency. Add recipient-scoped notifications with transactional outbox/dedup and preferences if included in approved release scope; do not equate Activity with Notification.
- **Dependencies:** M2–M5 visibility and playable-duration semantics; notification retention/delivery policy.
- **Deliverables:** Social API contract, abuse controls, optional notification inbox/outbox and replay tool.
- **Acceptance:** Repeated PUT creates one relation; DELETE remains possible after access revoked; timestamps finite/in-duration; comments author-only deletion unless explicit moderation; feeds/notifications never leak hidden content. Outbox replay creates at most one notification per event/recipient.
- **Tests:** Community/security suite, duplicate concurrent PUT, actor suspension/privacy changes, feed pagination, comment validation, recipient ID tampering and crash/replay notification tests when implemented.

## Milestone 7 — Administration, Moderation, and Security

- **Scope / baseline:** Django admin, reports and audited resolve/takedown/suspend exist. Complete authority, evidence and legal workflows rather than claim certification.
- **Tasks:** Staff least privilege/MFA, tamper-resistant action history, report rate limits, takedown suppression across every endpoint, appeal/reinstatement policy, retention/erasure and copyright intake review. Audit uploads/tokens/CORS/CSRF/production roles and secrets; close security register launch blockers.
- **Dependencies:** M2–M6; named operator/legal/privacy decisions. A private release may ship only minimal operator controls if not exposed publicly.
- **Deliverables:** Moderation runbook, permission tests, security risk disposition and incident/credential rotation procedure.
- **Acceptance:** Ordinary users see only own reports; exactly one target enforced; copyright evidence required; staff actions recorded atomically; suspension revokes sessions; deleted/private caches/media do not bypass takedown; unresolved critical risks block public release.
- **Tests:** Security suite plus complete actor matrix, staff self/superuser protection, closed-report race, raw origin denial, CSRF/CORS configuration, action-history mutation attempts and evidence-retention/deactivation interaction.

## Milestone 8 — API Completion and Production Readiness

- **Scope / baseline:** Complete approved backend API contract and production operational readiness. No React implementation or automatic infrastructure expansion.
- **Tasks:** Reconcile docs/generated OpenAPI; settle all proposed breaking changes; harden ingress, schema release process, migrations/cache initialization, static collection, health/readiness and monitoring. Configure encrypted DB/media backups and WAL strategy; schedule cleanup/token expiry; load-test declared workload; rehearse rollback/restore.
- **Dependencies:** All release-selected prior milestones, provider/region/budget decisions, secrets configured securely, production deployment access and storage durability plan.
- **Deliverables:** Versioned API documentation, deploy/rollback/restore runbooks, observability dashboards/alerts, test/load/restore evidence and explicit go/no-go checklist.
- **Acceptance:** Full regression passes; generated schema validates; production media works with Range and auth; no tracked secrets; backup restore verifies actual music and relational metadata; latency/queue/RPO/RTO targets demonstrated or revised with evidence; no unexplained required-check failures.
- **Tests:** Frozen fresh-environment setup, all pytest/Ruff/schema/drift checks, deployed HTTPS HTTP smoke, Nginx integration, load/soak with privacy transitions, worker crash, DB/storage outage and restore drill. Treat skipped/unrun targets distinctly.

## Later options and migration triggers

Object storage before multi-host deployment; direct/resumable uploads when request proxy limits harm normal users; multiple renditions/HLS when measured network/device behavior warrants; normalized tags/genre/credits when editorial/claim needs appear; analytics only with consent/retention policy; Redis/broker/external search only after measured limits. Every extension includes migrations, compatibility, authorization tests, backfill/rollback and operational ownership. None begins automatically after this document is committed.

## Milestone 3 completion addendum

M3 metadata/library/publication/playlist/order work is implemented on the M2 baseline. Added own-library/profile-track routes, publication readiness gate and first timestamp, revision-protected incremental membership operations, typed filters and read-only review admin. Existing normalized credits/collaboration relationships were retained. Public/playlist reads suppress inaccessible/unready tracks; deletion compacts membership and invalidates stale revisions. See [M3 report](MILESTONE_3_REPORT.md) for real checks and remaining limits.

Two original test fixtures assumed metadata-only publication/public visibility; their cases and existing assertions remain, with a stronger rejection assertion and ready-asset metadata fixtures for successful published scenarios. No fake audio bytes or new pipeline code was introduced. The existing end-to-end media smoke script now creates a draft and publishes only after its already-existing worker reports ready.

Next milestone requires explicit approval. M4 work remains upload isolation/staging, validated probing/processing, actual-byte accounting, storage/delivery correctness, recovery/cleanup and operational evidence. Existing legacy media code is preserved, not described as newly implemented by M3. No M4 or later feature was started here.

## Milestone 5 implementation update

M5 implements native PostgreSQL indexed search, taxonomy discovery, first-public playlist timestamps, qualified engagement daily counters and explainable metadata-related music. Existing social features are preserved from the original repository, not extended. No M6 work is authorized or started. Remaining optimizations include measured taxonomy projections, relevance/language tuning, cursor snapshots and multi-account abuse analysis. External search infrastructure, AI/personalized/social features remain deferred.

## Milestone 6 implementation update

M6 social interactions, comment editing/millisecond offsets, publication activity, optional feed keysets and transactional in-app notifications are implemented on existing models. Private-follow approvals and comment replies remain absent because existing profile privacy/flat comments do not require them. Legacy activity/API behavior is retained where compatible, including track-only public user activity. No M7 moderation/copyright feature, messaging, real-time transport, frontend or social-based playback ranking is started.


## Milestone 7

Milestone 7 moderation/security implementation is recorded in MILESTONE_7_REPORT.md. Milestone 8 remains unstarted and requires explicit approval.


## Final Milestone 8 integration

The final architecture, production/recovery/security status and external launch gates are
recorded in FINAL_MILESTONE_8_REPORT.md and PRODUCTION_RELEASE_CHECKLIST.md.
The generated FINAL_API_REFERENCE.md/openapi.json and REACT_INTEGRATION_GUIDE.md are the
current contract; earlier milestone reports remain historical evidence. M8 adds restricted
DB roles, encrypted recovery, offline MFA provisioning, private operations checks and
ordered moderation/audit indexes without replacing prior application functionality.
No React/frontend development is included.

## Local product milestone closures

M41 through M43 were verified in combined integration and committed locally
as separate implementation commits on `feat/frontend-m41-artist-profile-editor`
after independent candidate validation. Release acceptance is separate.
[Execution record](M41_M43_COMMIT_PLAN.md#execution-record) · [Combined integration review](../../evidence/integration-m41-m43.nBU2wz/INTEGRATION_REVIEW.md)

| Milestone | Local status | Closure record |
| --- | --- | --- |
| M41 — Artist Profile Editor | **CLOSED — VERIFIED** | [M41 closure](M41_ARTIST_PROFILE_EDITOR_CLOSURE.md) |
| M42 — My Tracks Management | **CLOSED — VERIFIED** | [M42 closure](M42_MY_TRACKS_MANAGEMENT_CLOSURE.md) |
| M42.1 — My Tracks Ordering and Presentation | **CLOSED — VERIFIED** | [M42.1 closure](M42_1_MY_TRACKS_ORDERING_AND_PRESENTATION_CLOSURE.md) |
| M43 — Playlist Collaboration and Track Picker Integration | **CLOSED — VERIFIED** | [M43 closure](M43_PLAYLIST_TRACK_PICKER_CLOSURE.md) |
| M44 — Playlist Track Management | **CLOSED — VERIFIED IN CURRENT COMBINED INTEGRATION** | [M44 closure](M44_PLAYLIST_TRACK_MANAGEMENT_CLOSURE.md) |

M44 delivers individual playlist reordering and removal for owners and authorized
shared editors alongside the existing M43 picker. M44.1 keeps displayed track order
and the mutation revision in sync after a shared-editor poll. The implementation and
tests were verified again and committed locally as `496674144ca43eb3c35dbedf04c7658a9f52ff49`.

## Private staging release verification

M45 adds the built React frontend to the existing TLS ingress and a disposable
loopback staging drill. Release acceptance still requires the approved worker
host, verified SMTP, and one complete journey with freshly processed audio.
[M45 verification](M45_PRIVATE_STAGING_INGRESS.md) · [Release readiness](M45_RELEASE_READINESS.md)

M46 verifies account email against an authenticated local STARTTLS receiver and
closes an upload cleanup gap after database rollback. The milestone separately
records prepared-media, playlist and privacy checks. AppArmor enforcement,
production SMTP and fresh-upload processing remain release gates.
[M46 verification](M46_PRODUCT_COMPLETION.md) · [Release readiness](M46_RELEASE_READINESS.md)

## Database, API and backend completion

M47 adds database constraints for media ownership, makes failed upload retry
atomic across the upload, media version and processing job, and indexes the
actual case-insensitive identity lookups. The [M47 verification record](M47_DATABASE_COMPLETION.md)
documents the local PostgreSQL results and upgrade procedure.

M48 aligns the v1 contract with runtime responses from PostgreSQL-backed
HTTP tests and fixes search validation and pagination. The
[M48 verification record](M48_API_COMPLETION.md) documents the operation
inventory, tested results and exclusions.

M49 closes two audio lifecycle gaps and verifies PostgreSQL, prepared-media
HTTPS, authenticated local SMTP and encrypted recovery. The release
decision remains gated on an approved host for real decoder enforcement,
fresh-upload playback and target SMTP. [M49 verification](M49_BACKEND_FINALIZATION.md)

### Final release decision

M47, M48 and M49 are locally complete. Backend feature development is
complete for the current scope. **NO-GO — Release approval remains blocked.**
The remaining work is release-gate verification on the approved host,
including AppArmor enforcement, real audio processing and fresh-upload
playback, and production SMTP delivery.
[Final release readiness](FINAL_RELEASE_READINESS.md)
