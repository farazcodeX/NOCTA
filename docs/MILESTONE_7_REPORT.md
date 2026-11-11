# Milestone 7 — moderation and security handoff

Backend only. Milestone 8 and frontend work are not started. The implementation
commit containing this report is delivered on `feat/milestone-7-moderation-security`;
the exact final SHA is supplied in the chat handoff and remote branch.

## A. Repository and baseline

Started from verified remote branch `feat/milestone-6-social-features`, exact commit
`2a7d12d0920ce368340e680253f80b90eb11038e`. The original checkout was clean on
`work` at `69c16dea9e70f599cc42c300951258f732ed74e8`. Contrary to the brief's
assumption, that commit records merge PR #8 from Milestone 6 into main. The requested
new branch was nevertheless created directly from the exact Milestone 6 commit.
No main or historical milestone branch was modified or merged.

Git native read access was verified. `gh api repos/farazcodeX/NOCTA/pulls/8` and
`gh run list --repo farazcodeX/NOCTA --branch feat/milestone-6-social-features --limit 3`
returned Forbidden from api.github.com. Therefore PR state/remote CI status cannot
be independently verified here; merge history is Git evidence, not an API claim.

Untouched native baseline: first run367 passed/2 real-decoder fixture failures
(FLAC/Ogg); repeat369 passed/0 failed/0 skipped in39.46s. No test or decoder assertion
was weakened. Untouched hardened baseline:369 passed/0 failed/0 skipped in52.62s,
with decoder preflight passing. A separate Git archive of the baseline was mounted
read-only to avoid validating evolving source during the image build. Native and
container suites are run sequentially because both use the disposable test_nocta
name; an initial overlapping invocation produced duplicate-test-database setup
errors, which were resolved by serializing the runs rather than resetting user data.

New dependency: django-otp1.7.5, pinned in uv.lock and hash-exported requirements.txt.
Python3.12.14/uv0.13.5, PostgreSQL17 and the existing Docker/FFmpeg/Bubblewrap stack
were retained. No broker, microservice, external moderation service or frontend.

## B. Reporting and moderation

Existing Report and ModerationAction are preserved. Reports support tracks,
playlists, accounts, comments and reposts through explicit validated relationships.
Categories: abuse, copyright, other, harassment, hate, spam, fraud, impersonation,
unsafe, inappropriate. Reporter identity comes from authentication. Duplicate
reporter/target/category/description submissions return the original report;
conflicting descriptions409. Rate limits and actor locks supplement integrity.
Own report list/detail/withdraw remain private, including when requester is staff.

Case lifecycle is explicit: open/investigating/escalated/resolved/dismissed.
Revision checks prevent lost decisions; close/reopen requires a reason. Eligible
moderators can assign, note, add evidence references, transition, enforce, restore
and explicitly link related reports. Linking preserves prior case/audit provenance.
Case responses include limited report details; history is available per case.
The staff API is the mutation workflow, with read-only Admin inspection.
See REPORTING_AND_CASES.md and MODERATION_API.md.

## C. Copyright protection

CopyrightComplaint is separate from reports and enforcement. It stores claimant,
contact, rights-holder/work identification, signature, declaration acknowledgements,
evidence references, policy snapshot and idempotency key. Required identity fields
and declaration names are deployment-configurable. Claimants see only their limited
status; sensitive staff DTOs require review_copyright plus MFA.

Explicit review/information/accepted/rejected/restricted/resolved transitions are
revision-protected. Acceptance itself never removes content. Confirmed quarantine
requires content-enforcement authority and a reviewed accepted complaint. Evidence
references retain original media/owner metadata; no public evidence URL is created.
Claimants and owners use separate status/notices. Appeals are internal review,
not a statutory counter-notice. Legal form wording, jurisdiction, deadlines,
information-request transport and retention need external legal/operations review.
See COPYRIGHT_WORKFLOW.md.

## D. Content enforcement

ContentRestriction records hide/quarantine/comments independently of user visibility,
publication and legacy taken_down settings. Hide/quarantine conservatively deny
catalog and media access, including owner reads. Comments disables new/edited
comments while leaving the source playable. Expiry/restoration ends only one
record; overlapping actions remain effective.

Shared policy filters direct catalog, libraries, artwork, playlists, shares, search,
discovery, related results, source feeds/notifications, comments and reposts. Actor
suspension also filters profiles, follow lists and artist-prefetch eligibility.
Every new stream/Range/waveform/ticket request checks live state; previously issued
tickets do not override a restriction. Actual Nginx verification covers this, not
only mocked X-Accel headers. Bytes already delivered/in flight cannot be recalled.

Evidence pins MediaVersion references and metadata. Cleanup cannot retire held
versions; user catalog/audio deletion is refused while held. Replacement can retain
earlier evidence. Referenced comments/reposts are protected from destructive user
removal. Evidence has conservative indefinite retention until a separately reviewed
release policy exists; monitor storage/privacy implications. No automatic permanent
purge is implemented. See CONTENT_ENFORCEMENT.md.

## E. Account enforcement

AccountEnforcement supports warning, suspension and upload/publish/comment/
interaction capability restrictions, optional expiry, explicit actor/reason/case.
Suspension revokes existing AuthSessions and token versions and blocks login,
refresh, authenticated APIs, ticket sessions and public owner content. New catalog,
upload receive/complete/retry, worker reserve/activation and social writes check
capabilities. Role/permission checks prevent moderators targeting staff/superusers.

Live timestamp predicates expire restrictions immediately; expire_enforcement
appends expiry records and ends elapsed rows without deleting history. Restoration
never resurrects revoked tokens. Overlaps remain independently effective.
Restricted review-access tokens let suspended active users read owned notices and
appeal, while ordinary authentication rejects those tokens. Legacy resolve/suspend
retains its old is_active deactivation semantics and also records enforcement;
that legacy deactivation requires administrator reactivation, unlike new suspension.
See ACCOUNT_ENFORCEMENT.md.

## F. Staff security, appeals and audit

Django permissions separate case reviewers, content enforcement, copyright review,
account enforcement, appeal review and auditors. Setup creates groups without
promoting anyone. API role management is MFA-superuser-only and revokes sessions.
User/Group privilege edits cannot be performed by ordinary moderation staff.

Staff API step-up uses django-otp TOTP verification with replay protection and a
short cache proof bound to the live JWT session/version. Admin uses OTPAdminSite.
Password-only re-enrollment after a confirmed device is refused. Offline recovery
requires a separate administrator, reason and confirmation, audits removal and
revokes sessions. Raw seed editing forms are disabled. Enrollment credentials are
private/no-store, never automatically logged. Initial staff enrollment ceremony,
protected database/backups, HTTPS and shell control remain operational requirements.

Appeals are owner-only, deadline-bound and unique per action. A separate authorized
reviewer can uphold/refer/shorten expiry/reverse. Copyright review permission is
also required for copyright cases. Filing never stays enforcement; original actors
cannot decide their own appeal. No original decision/history is overwritten.

AuditEvent and historical ModerationAction have PostgreSQL UPDATE/DELETE guards.
New audit ORM saves/deletes are also prohibited; APIs/Admin are read-only. Events
contain actor/case/target/request ID and decision metadata, not automatic token,
password, OTP seed, media key or claimant contact copies. DB owners can bypass
triggers/DDL/TRUNCATE: isolate migration/runtime roles and protect backups. See
STAFF_SECURITY.md, APPEALS.md and AUDIT_LOGGING.md.

## G. Database and preservation

Additive moderation migrations0002–0005 add the new entities/relationships,
exactly-one-target checks, unique claimant/key, case/kind and appeal/action
constraints, queue/account indexes, choices and policy snapshot. Migration0003
links existing reports to cases and installs audit guards. Historical migrations
are unchanged. Existing accounts, sessions, catalog, credits/collaborations,
upload/media/job/playback/social rows are retained.

The explicit M6 moderation upgrade regression migrates an old report/action to
latest and checks UUIDs, original text, target and action history. Existing M3/M4/M6
upgrade regressions remain in the full suite. Real PostgreSQL thread tests cover
case revision conflicts and duplicate report serialization, alongside retained
catalog/media/social concurrency coverage. No SQLite replacement or disabled tests.

## H. Security assessment and limitations

SECURITY_ASSESSMENT.md records threats, inherited controls, new controls and trust
boundaries across auth, authorization, media, jobs, privacy, abuse, logging and
infrastructure. Existing CORS/CSRF/HTTPS/security headers/private storage/Range/
request-ID and safe logging contracts remain. Decoder profiles are unchanged.
This is an implementation review, not penetration testing, legal compliance or
production certification.

Remaining deployment work includes legal policy, secure supplemental claimant
communication, evidence release/retention, MFA enrollment/recovery ceremony,
restricted runtime DB roles, TLS/proxy controls, capacity/abuse monitoring,
backups/log retention and host patching. Local Docker reports seccomp/rootless/
cgroupns but no AppArmor capability. Existing CI AppArmor policy remains configured;
local results do not prove AppArmor enforcement or remote Actions success.

## I. Verification

Final native: **423 passed,0 failed,0 skipped in60.06s** (369 baseline +54 new).
Final hardened container: **423 passed,0 failed,0 skipped in70.99s**, plus real
isolated decoder preflight PASS. The container used read-only root,tmpfs,all
capabilities dropped,no-new-privileges and the unchanged custom seccomp profile.
Ruff,formatting141 Python files,Django/database checks,additive migration application,
upgrade/concurrency regressions,migration drift,strict OpenAPI and whitespace checks
pass. The real Nginx verification also passes the extended enforcement assertions.
Local validation logs are retained outside the checkout under
/workspace/nocta-onboarding/m7-verified-{native,container,nginx}.log.

Intermediate failures included a shared summary query typo, a schema authenticator
name collision and missing enum overrides, a newly introduced test rate-setting
leak, and tests requiring staff MFA fixture updates. They were corrected and the
complete suites rerun; no failed verification is silently counted as a pass.
No prior assertions were removed, skipped or weakened. Two existing staff fixtures
were strengthened for OTP-verified access while preserving their assertions.
The Nginx helper additionally expects held-evidence deletion denial after review;
unaffected deletion behavior remains covered by existing tests.

Commands used (from /workspace/NOCTA):

```sh
UV_CACHE_DIR=/workspace/.cache/uv uv sync --frozen
UV_CACHE_DIR=/workspace/.cache/uv uv run --frozen python scripts/check_backend.py
UV_CACHE_DIR=/workspace/.cache/uv uv run --frozen python scripts/bootstrap.py
UV_CACHE_DIR=/workspace/.cache/uv uv run --frozen python manage.py setup_moderation_roles
UV_CACHE_DIR=/workspace/.cache/uv uv run --frozen python manage.py expire_enforcement
UV_CACHE_DIR=/workspace/.cache/uv uv run --frozen python scripts/verify_media_http.py
docker build --target ci --secret id=proxy_ca,src=/etc/ssl/certs/ca-certificates.crt -t nocta-m7-ci .
docker run --rm --read-only --tmpfs /tmp:mode=1777 \
  --tmpfs /app/var:uid=1000,gid=1000,mode=0700 --cap-drop ALL \
  --security-opt no-new-privileges:true \
  --security-opt seccomp="$PWD/deploy/media-worker-seccomp.json" \
  --network container:nocta-db-1 --env-file .env \
  --mount type=bind,src="$PWD/.venv/lib/python3.12/site-packages",dst=/opt/test-deps,readonly \
  -e PYTHONPATH=/opt/test-deps -e DJANGO_SETTINGS_MODULE=nocta.settings.test \
  --entrypoint /bin/sh nocta-m7-ci -ec \
  'python scripts/verify_decoder_runtime.py; python -m pytest --ds=nocta.settings.test -q -p no:cacheprovider'
git diff --check
```

Native decoder commands run outside the surrounding agent command sandbox so the
application can establish its own unchanged Bubblewrap isolation. Tests validate
real decoding; no bypass, assertion disabling or checksum/TLS workaround was used.
OpenAPI strict validation is part of check_backend; PostgreSQL upgrades/concurrency
are part of the full pytest run. Nginx creates/drops its own disposable database,
private media and processes and exercises actual upload, separate worker, GET/HEAD,
closed/open/suffix ranges206, invalid ranges416, If-Range, private no-store,
session/ticket expiry/revocation, public publication, quarantine ticket denial,
restoration, account suspension and direct internal URI404.

## J. Outstanding work

No Milestone 8 or frontend work is included. See the concrete legal/deployment
requirements above. Remote PR/CI status remains unverifiable due to API access.
Operational expiry scheduling and evidence retention/release are not invented
as new infrastructure. The handoff does not claim fresh deployment certification.

## Changed files

- `.env.example`
- `README.md`
- `apps/accounts/admin.py`
- `apps/accounts/sessions.py`
- `apps/accounts/views.py`
- `apps/audio/cleanup.py`
- `apps/audio/services.py`
- `apps/audio/uploads.py`
- `apps/audio/views.py`
- `apps/catalog/media.py`
- `apps/catalog/policy.py`
- `apps/catalog/services.py`
- `apps/catalog/views.py`
- `apps/discovery/queries.py`
- `apps/moderation/admin.py`
- `apps/moderation/admin_config.py`
- `apps/moderation/admin_site.py`
- `apps/moderation/api.py`
- `apps/moderation/management/commands/expire_enforcement.py`
- `apps/moderation/management/commands/recover_staff_mfa.py`
- `apps/moderation/management/commands/setup_moderation_roles.py`
- `apps/moderation/migrations/0002_accountenforcement_appeal_auditevent_case_and_more.py`
- `apps/moderation/migrations/0003_audit_integrity.py`
- `apps/moderation/migrations/0004_alter_report_status.py`
- `apps/moderation/migrations/0005_copyrightcomplaint_policy.py`
- `apps/moderation/models.py`
- `apps/moderation/policy.py`
- `apps/moderation/serializers.py`
- `apps/moderation/services.py`
- `apps/moderation/views.py`
- `apps/social/policy.py`
- `apps/social/services.py`
- `apps/social/summary.py`
- `apps/social/views.py`
- `docs/ACCOUNT_ENFORCEMENT.md`
- `docs/API_SPECIFICATION.md`
- `docs/APPEALS.md`
- `docs/AUDIT_LOGGING.md`
- `docs/CONTENT_ENFORCEMENT.md`
- `docs/COPYRIGHT_WORKFLOW.md`
- `docs/DATABASE_DESIGN.md`
- `docs/DEVELOPMENT.md`
- `docs/DEVELOPMENT_ROADMAP.md`
- `docs/MILESTONE_7_REPORT.md`
- `docs/MODERATION_API.md`
- `docs/MODERATION_ARCHITECTURE.md`
- `docs/REPORTING_AND_CASES.md`
- `docs/SECURITY_AND_RELIABILITY.md`
- `docs/SECURITY_ASSESSMENT.md`
- `docs/STAFF_SECURITY.md`
- `nocta/schema.py`
- `nocta/settings/base.py`
- `nocta/urls.py`
- `pyproject.toml`
- `requirements.txt`
- `scripts/verify_media_http.py`
- `tests/moderation_helpers.py`
- `tests/test_auth_accounts.py`
- `tests/test_community.py`
- `tests/test_moderation_security.py`
- `uv.lock`
