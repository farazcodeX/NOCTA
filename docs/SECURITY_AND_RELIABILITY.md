# Security and reliability assessment

Status: threat model and release requirements, not a penetration-test report. Trust boundaries are Internet→ingress→API, API→PostgreSQL, untrusted upload→decoder, API/worker→private storage, and staff→moderation evidence. Treat authenticated users and file contents as untrusted. See [audio lifecycle](AUDIO_ARCHITECTURE.md) for byte-level processing and [API](API_SPECIFICATION.md) for status conventions.

## Risk register

| Risk | Mitigation / existing foundation | Required evidence or remaining gap | Owner / gate |
|---|---|---|---|
| Password theft or credential stuffing | Django password hashing/validators; no password logging; TLS; scoped auth throttle currently 20/hour | Add ingress IP/account velocity limits, breached-password policy review and staff MFA; avoid attacker-controlled account lockout DoS | Accounts / M2, M7 |
| Stolen or replayed JWT | Access 10 min, refresh 7 days, rotate + blacklist; token_version checked with active account; reset/logout/suspension revoke sessions | Test concurrent refresh and revocation; key rotation procedure and refresh-token retention cleanup; never place JWT in URL | Accounts / M2 |
| Reset/verification enumeration or replay | Generic 202 email response; SHA-256 challenge digest, one-hour expiry, row-locked consumption, password revalidation | Timing/SMTP failure must not reveal account eligibility; invalidate superseded challenges as a proposed hardening; redact tokens in console logs outside isolated dev | Accounts / M2 |
| Broken object authorization | Visibility querysets on lists and objects; owner/editor checks on writes; no edit authority from credits | Test every indirect path: artwork, share, waveform, feed, related seed, report target and pagination counts; reassess state under lock at mutation time | Catalog / M3–M7 |
| Private audio leakage / origin bypass | No public media directory; application checks before Nginx internal redirect; scoped 60s ticket and no-store | Verify raw paths unreachable and proxy logs redact tickets; object/CDN signing and revocation are unimplemented; privacy cannot recall in-flight bytes | Audio / M4, M8 |
| Decoder exploitation, SSRF, malicious media | Allowlisted container+codec, local opaque paths, FFmpeg subprocess argument arrays, timeouts, metadata stripping | Run probe and decode in no-network resource-isolated worker; existing synchronous FFprobe and waveform subprocess isolation are incomplete; scan/quarantine where justified, do not call MIME checks antivirus | Audio / M4 |
| Upload/disk/CPU exhaustion | 100 MiB, 1 hour, per-user reserved quota, upload throttle 30/hour, bounded worker concurrency | Ingress/temp-volume caps, account+IP limits, concurrent-upload caps, actual output accounting; quotas do not prevent unreserved pre-probe staging exhaustion today | Audio / M4, M7 |
| Path traversal / executable artwork | UUID keys, resolved MEDIA_ROOT containment, no original-name paths; Pillow format/pixel/byte limits | Re-encode artwork, patch decoder, validate symlinks/storage permissions, serve nosniff content type; no SVG/HTML upload support | Audio/catalog / M4 |
| Lost quota/order updates | Atomic account reservation and playlist revision/row locks, DB uniqueness | Parallel transaction tests and accounting reconciliation; no blind retries that duplicate bytes or memberships | Catalog/audio / M3, M4 |
| Spam and API abuse | Idempotent social PUT, max lengths, search <=200 chars, pagination <=100; default anon100/hour,user2000/hour | DRF throttles are approximate and cache-backed, not strict security or bandwidth limits; perimeter controls, report/comment limits, ranking abuse monitoring | Social / M6, M7 |
| Suspended accounts remain visible | is_active checks, token_version invalidation, suppression in public querysets | Test caches, media tickets, feeds and existing connections; no staff shortcut that allows moderated streaming | Moderation / M7 |
| Copyright abuse / unauthorized staff action | Reporter-scoped evidence, exactly-one target, rights/contact fields, PROTECT FKs, transactional ModerationAction | Role-specific staff permissions, audit immutability and evidence access logs, appeal/counter-notice and retention policy; legal review before public launch | Moderation/product / M7 |
| Secret exposure / unsafe config | Private ignored .env, production secret length/hosts checks, secure cookies, trusted-proxy opt-in | Secret manager deployment, rotation, redacted error aggregation; do not commit generated credentials or treat environment placeholders as raw secrets | Operations / M1, M8 |
| Database compromise | Parameterized ORM, FK/unique/CHECK constraints, private DB network | Production least-privilege role, TLS off host, separate backup credentials, tested restores and encrypted snapshots; dev Compose role is not production policy | Operations / M8 |
| SQL/search denial of service | Field allowlists, bounded search/page sizes | Profile OR visibility/join queries, statement timeouts, connection budget, concurrent-index plan; no unbounded per-result query loops | Catalog / M5 |
| Lost/stuck/duplicated background work | Job created with asset, SKIP LOCKED claims, lease token, three attempts and safe error code | Jitter/backoff, terminal failure alerting, crash/deletion races, retry tooling and attempt-key cleanup; no claim of exactly-once execution | Audio / M4 |
| Media/database divergence | Deferred StorageGarbage and immutable attempt keys | Schedule cleanup, sweep abandoned staging/orphans with grace period, inventory reconciliation and backup consistency manifest | Operations/audio / M4, M8 |
| Sensitive logs or telemetry | Proposed structured events/request IDs, no passwords, emails, tokens or media paths by default | Nginx `$uri` log format rather than query-bearing URI; scrub trace/error tools and avoid raw request bodies; access-log redaction integration test | Operations / M8 |
| Cross-origin/CSRF and admin compromise | Explicit CORS allowlist; session admin uses Django CSRF; production HTTPS cookies | CORS is not auth; prohibit wildcard credentialed origins; restrict admin ingress, MFA, CSRF tests; trust forwarded headers only from ingress | Accounts/operations / M7 |
| Supply chain and FFmpeg vulnerabilities | uv frozen lock, hashed pip requirements in container, pinned toolchain in CI | Scan/update dependencies and base images, rebuild after CVE fixes, preserve TLS/checksum verification; lockfiles alone do not prove safety | Operations / M8 |

## Permission precedence

1. Invalid credential fails authentication; do not silently downgrade a presented invalid token to anonymous.
2. Deleted content is unavailable. Public views require active owner, public visibility, publication where applicable and not taken down. Owner may read some moderated metadata; playback never bypasses takedown or owner suspension.
3. Private track access is owner-only; playlist collaborator access is not track access. Social relationships and credited artists grant no media entitlement.
4. Endpoint-specific actions then enforce owner/editor/author/staff checks. Staff moderation must be recorded and is not an implicit ordinary user edit bypass.
5. Read policies must apply to search, counts, aggregate ranking and cached responses. Mutations recheck relevant state after acquiring a lock. This is the proposed consistency rule; existing mutation paths need a race audit.

## Failure handling and recovery

| Failure | User behavior | Recovery |
|---|---|---|
| PostgreSQL unavailable | Fail metadata/auth checks closed; no media signed grant from stale cache | Alert, restore connectivity, bounded retries only for safe operations |
| Storage missing/full | No ready response for missing bytes; stream 503; new upload rejected safely | Free/recover space; reconcile metadata; operator may reprocess retained originals |
| Worker crash | Asset remains queued/processing, never falsely ready | Lease expires, another attempt claims; fence stale output commit |
| SMTP failure | Generic user response where safely supported; do not lose intended send silently | Proposed durable outbox, bounded retries, provider alerts; no email content in logs |
| Delete succeeds in DB but storage fails | Object remains private; quota release semantic documented | Durable garbage queue retries; separate physical-capacity alert prevents overcommit |
| DB restore older than storage | Unknown objects remain private, not automatically exposed | Inventory compare, quarantine orphan keys before deletion, validate active pointers |
| Moderation races with delivery | Next application authorization denies; in-flight bytes may complete | Short grants, origin protections, CDN invalidation when introduced; agree SLA |

Backup proposal: encrypted daily full database backups plus continuous WAL archiving for a proposed <=15-minute RPO; versioned/off-host media backup; target <=4-hour RTO. These are **unproven targets** requiring budget and restore exercises, not current capabilities. Restore in isolation, verify schema version, foreign keys, users, quota totals, ready media checksums and report/audit retention. Never restore a dump into a public test endpoint containing real personal data.

Incident procedure: record request/job IDs and time; contain compromised account/credential through revocation and scoped access restriction; preserve legal/operational evidence; repair/reprocess from immutable originals; verify recovery and document impact. Never include credentials in incident reports. Log retention proposal 30 days, notification retention 90 days, raw analytics retention 30 days; legal hold overrides ordinary erasure under approved policy. No durations are implemented here.

## Required security tests and launch blockers

Test unauthenticated/owner/nonowner/collaborator/staff/suspended actors against each sensitive route, including opaque UUID tampering. Test reset reuse, refresh replay, logout invalidation, concurrent quota/order writes, decoder timeout, lease fencing, direct-origin denial and private content after caching/takedown. Verify production settings reject weak secrets/debug/unsafe hosts and verify TLS/proxy configuration externally.

Public-launch blockers: legal takedown/appeal and retention policy, staff protection, tested private production delivery, upload isolation, actual-byte accounting, scheduled cleanup, monitored backups and restore drill. Existing 47 passing tests establish a useful baseline but do not satisfy every launch gate or constitute a security audit.

## Milestone 2 implemented account controls

The risk register above is the historical M0 assessment; M2 closes the account-specific gaps as follows. A database AuthSession row, account token_version and SimpleJWT password fingerprint are checked on each new JWT request. Current-device and global logout are separate explicit operations; legacy logout retains global semantics. Refresh is serialized with User→Session locks, one-time jti rotation/blacklisting, absolute expiry and no persisted raw tokens from new issuance paths. Replayed old refresh tokens fail but do not automatically kill the valid winning family. Pre-M2 tokens require re-login.

Challenge issuance/resend invalidates older same-purpose tokens. Issue/consume share User→Challenge lock order, expiry is configurable, and consumption is atomic/one-time. Reset revokes every session. Known/unknown/inactive email requests share202/message even on SMTP failure; only digests are stored. SMTP is synchronous/outside user locks with a bounded timeout; timing differences and send/crash/resend recovery remain explicit limitations rather than an enumeration/durability guarantee.

JWT HS256/issuer/audience are explicit; an independent environment signing key is configurable/recommended. Public/own profile serializers preserve privacy and block privilege/email/user-ID reassignment. Email changes are not a public API; admin email changes require re-verification and session revocation. Account-sensitive operations have shared IP plus operation/hashed-identity cache-backed budgets; untrusted forwarded addresses are ignored by default. Limits remain approximate under concurrent requests; no Redis or strict perimeter enforcement was introduced.

Admin session metadata/revocation respects model permissions and logs staff revoke actions. Legacy OutstandingToken raw strings are hidden in admin, not extracted or backfilled. Staff MFA, remote SMTP deliverability, key rotation, dedicated database roles and load testing remain production work. Current-session JWT revocation does not revoke already issued account-version playback tickets (existing60-second TTL); global revocation does. Authorization already completed/in-flight bytes cannot be recalled.

Detailed implemented behavior and threat limits: [authentication](AUTHENTICATION.md). Original99 tests are retained, plus account workflow/security/concurrency tests; actual final counts and verification evidence are in [M2 report](MILESTONE_2_REPORT.md).

## Milestone 3 catalog controls

Catalog services now recheck owner/editor, actor status, moderation/deletion, media readiness and referenced-track eligibility under PostgreSQL row locks. Public track querysets require ready published assets; every playlist read filters membership before counting/pagination. New item-list positions are dense relative to visible tracks so hidden item gaps/counts are not exposed. Non-owner private artist credits are hidden from output/filtering. Catalog responses are private,no-store.

Item revisions protect against lost reorder updates; appends/removes/moves are atomic, <=1000 unique tracks and nonnegative positions. Track deletion removes memberships and compacts position/revisions, retaining surviving membership identity/history. No-key-update row locks are necessary for FK-compatible concurrent metadata operations; the cross-owner deletion scenario is covered by real PostgreSQL tests. Admin review cannot bypass readiness/ordering/moderation through unrestricted model editing. These controls do not replace file validation, object/delivery authorization, hard-purge/retention policy, or production load tests.

## Milestone 4 implementation update

The current media security contract is in [uploads](AUDIO_UPLOADS.md), [processing](AUDIO_PROCESSING.md) and [streaming](AUDIO_STREAMING.md). Decoder isolation is now enforced with Bubblewrap namespaces and resource limits, rather than an architectural target. Session-bound v2 tickets check the live AuthSession on every new stream request; earlier statements that tickets survive individual logout are historical and superseded. Active bytes cannot be recalled. Whole-file staged uploads count actual bytes/checksums and lock the account ledger; candidate activation is fenced and preserves working versions. Shared DRF throttles remain approximate, while PostgreSQL quotas and pending-upload constraints are hard limits. Private responses are no-store and query strings must be excluded from all ingress logs.

## Milestone 5 implementation update

M5 public search applies public eligibility in SQL even for the owner; credit/profile joins exclude private/inactive identities. No shared result caching is used. Bound queries use plain tsquery and parameterized ORM/SQL. Qualified engagement needs live JWT session, authorized handoff, elapsed time and hard account/day caps, with transactional deduplication. This does not prove human listening or resist coordinated multi-account attacks. Schedule metric retention; no IP/device fingerprints or raw credentials are stored. Details: PLAYBACK_EVENTS.md.

## Milestone 6 implementation update

M6 derives every actor/recipient from authentication and server ownership. Public feeds/notifications re-evaluate source/profile/media eligibility in SQL. Private profiles stay hidden and unfollow grants nothing. Transactional source keys, DB constraints and row locks prevent duplicate effects; no social writes affect playback metrics. Configurable approximate scoped throttles supplement integrity, not guarantee bot resistance. Comments are plain text and must be escaped by clients. No cached shared private response or raw authentication secret is added. See social policy documents.


## Milestone 7

Milestone 7 integrates live moderation policy, session revocation, staff permission separation, django-otp staff verification and PostgreSQL append-only audit guards. See SECURITY_ASSESSMENT.md, STAFF_SECURITY.md and CONTENT_ENFORCEMENT.md for guarantees and deployment limits.
