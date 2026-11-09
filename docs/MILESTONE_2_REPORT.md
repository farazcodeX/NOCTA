# Milestone 2 — implementation and verification report

Starting commit: `7df349474a536f0e6fc3728e6e262e686b6dd653`. Implementation branch: `feat/milestone-2-auth-accounts`. The final commit hash/push result are in the delivery message accompanying this committed report. Milestone 0/1 historical branches are not rewritten.

## Assessment and implementation

The M1 modular project, custom UUID User/manager, profile fields, PostgreSQL constraints/migrations, SimpleJWT dependency, token_version revocation, challenge digest model, safe logging, DRF conventions and existing product routes were retained. The documented architecture was reviewed against actual code, including account views/serializers/admin, middleware, settings, historical migrations and all baseline tests.

The central missing capability was current-device logout: the baseline only invalidated all sessions through token_version. Old verification/reset challenges also remained usable after resend, login lookup was case-sensitive and there was no account-session inventory. This milestone adds a durable session relation and hardens those workflows without replacing User, hashing, crypto libraries or domain services.

- Registration uses the existing Django manager/password validators, canonical lowercase identities and existing database uniqueness constraints. Optional password_confirm is checked; omission preserves old clients. Read-only/unknown privileges and IDs cannot be assigned. Django production hashing remains unchanged.
- Login uses Django authenticate, accepts case-insensitive usernames and returns the existing access/refresh shape. Unverified accounts may authenticate/manage profiles under the existing creator-verification policy; inactive/suspended/deactivated accounts are rejected.
- SimpleJWT remains responsible for JWT signatures, type/expiry validation and blacklist metadata. Explicit HS256, issuer/audience and environment signing-key configuration are added. Defaults are10-minute access and7-day absolute sessions. Refresh rotation never extends the original session expiry.
- AuthSession checks make current-device and global revocation effective for subsequent access/refresh authentication. User→Session row locks serialize mutations; refresh revalidates under lock and compares the current jti digest. Old replay is rejected, not used to kill the valid winning family. Newly generated OutstandingToken rows have raw token values cleared within the same transaction.
- Legacy logout keeps global semantics and refresh-ownership validation. New current/all logout and owned-session listing/deletion do not trust client user IDs. Reset, deactivation, account-wide revocation and admin security changes invalidate sessions. Deactivation consumes pending challenges. Direct password changes invalidate access/refresh through the library password fingerprint.
- Challenge resends atomically consume older same-purpose challenges. Issue/consume share User→Challenge lock order; only digest/expiry/purpose/consumed are stored. Confirmation is one-time and purpose-bound. SMTP runs outside user locks via a small service, with bounded timeout, generic202 on failures and invalidation of the unsent challenge. Synchronous delivery and timing limits are explicitly documented.
- Public/own profile shapes remain unchanged and privacy is enforced. Names/biography/avatar/privacy are editable only through the caller's own profile. Email, privilege/status/quota/session fields stay protected; public email change is deliberately unavailable. Admin email change clears verified and revokes sessions/challenges.
- Shared auth plus per-operation IP/hashed-identity cache budgets are configurable. Default proxy count0 prevents untrusted X-Forwarded-For bypass. No Redis or unnecessary dependency was introduced. All sensitive account/session/me responses are no-store. Admin exposes safe session metadata/actions, logs staff session revocations and hides legacy raw OutstandingToken strings.

## Database and migration safety

New `AuthSession`: UUID PK, User FK/CASCADE, token_version, SHA-256 current-refresh-jti digest, created_at/updated_at, last_used_at, absolute expires_at, revoked_at. Index `(user,-created_at)` and CHECK expires_at>created_at. No raw bearer/password/device fingerprint fields. `last_used_at` is issuance/last refresh, not every read.

Only additive `apps/accounts/migrations/0002_authsession.py` was created. It creates the new table/index/constraint, has no data rewrite/backfill and preserves all historical migrations. Existing account/challenge/domain rows remain. A real scratch-PostgreSQL upgrade from accounts.0001 to all current migrations preserved an existing User's biography and identity; the new session table was empty as expected. Only the newly created scratch database was dropped afterward. The development database applied0002 successfully without reset.

**Rollout compatibility:** pre-M2 JWTs lack sid/issuer/audience and are intentionally rejected. Require re-login and drain/restart old auth processes. Existing routes and profile/token-pair/registration success shapes remain compatible; optional confirmation fields and bounded input constraints are additive security changes. Rolling back after issuing sessions requires a deliberate re-login plan; no automatic live downgrade was performed.

## API handoff

Complete 21-method account/profile inventory, permissions, schemas, errors and realistic examples are in [ACCOUNT_AND_PROFILE_API.md](ACCOUNT_AND_PROFILE_API.md). New paths:

- POST `/api/v1/auth/logout-current/`
- POST `/api/v1/auth/logout-all/`
- POST `/api/v1/auth/verification/resend/`
- GET `/api/v1/me/sessions/`
- DELETE `/api/v1/me/sessions/{id}/`

Existing registration, login, refresh, legacy logout, verification request/confirm, reset request/confirm, deactivation, own-profile GET/PUT/PATCH, public profiles/list/avatar remain. No track/audio/playlist/search/social/notification/frontend implementation was added.

## Changed-file inventory

| File | Purpose |
|---|---|
| `.env.example` | Safe JWT/session/challenge/SMTP/proxy/rate configuration defaults |
| `README.md` | Link current account implementation and rollout notes |
| `apps/accounts/models.py` | Add AuthSession, preserve User/AccountChallenge schema |
| `apps/accounts/migrations/0002_authsession.py` | Additive table/index/constraint |
| `apps/accounts/sessions.py` (new) | Library-backed issuance, fixed-expiry rotation, validation and current/global revocation |
| `apps/accounts/authentication.py` | Check session ownership/status; sanitize malformed identity claims |
| `apps/accounts/serializers.py` | Optional password confirmation, bounded normalized login, session metadata serialization |
| `apps/accounts/services.py` | Serialized digest challenge issuance/resend/consumption and safe SMTP failure handling |
| `apps/accounts/throttles.py` (new) | Operation IP and HMAC-normalized-identity cache limits |
| `apps/accounts/views.py` | Preserve old operations, add session actions, no-store responses and atomic deactivation |
| `apps/accounts/urls.py` | Five additive route patterns |
| `apps/accounts/admin.py` | Safe session administration, security-change revocation and hidden raw tokens |
| `nocta/settings/base.py` | Explicit JWT claims/algorithm, bounded lifetime/TTL/mail/proxy settings and configurable rates |
| `tests/test_auth_accounts.py` (new) |86 workflow/security/concurrency/configuration cases |
| `docs/AUTHENTICATION.md` (new) | Architecture, lifecycle, rollout, configuration and security limits |
| `docs/ACCOUNT_AND_PROFILE_API.md` (new) | Full inventory, payloads, permissions, errors and examples |
| `docs/API_SPECIFICATION.md` | M2 implemented account addendum, baseline entries retained |
| `docs/SECURITY_AND_RELIABILITY.md` | Actual account controls and remaining threat limitations |
| `docs/DEVELOPMENT.md` | Migration/rollout/email/proxy/rate settings and operational guidance |
| `docs/DATABASE_DESIGN.md` | Implemented AuthSession schema/lock-order addendum |
| `docs/TECHNICAL_DECISIONS.md` | D17: stateful sessions, trade-offs and compatibility |
| `docs/MILESTONE_2_REPORT.md` (new) | This final handoff/evidence |

All nine preexisting test modules (the 99-case baseline), historical migrations, account User fields, out-of-scope domain code, requirements/lockfiles and project dependencies are unchanged. No real credential, environment file, generated schema, email log or local media is committed.

## Validation evidence

Before source modification:

```bash
.venv/bin/python scripts/check_backend.py
DJANGO_SETTINGS_MODULE=nocta.settings.test .venv/bin/python manage.py spectacular --file /tmp/nocta-m2-baseline.yaml --validate --fail-on-warn
```

Baseline: **99 passed, 0 failed, 0 skipped** (21.20s); lint/format, database checks, migration consistency and strict OpenAPI passed. All 99 also passed after the initial implementation (22.55s), without editing their assertions.

Final canonical command:

```bash
.venv/bin/python scripts/check_backend.py
```

Runs these subprocess commands with test settings and locally injected connection configuration:

```bash
python -m ruff check .
python -m ruff format --check .
python manage.py check --database default
python -m pytest --ds=nocta.settings.test -q
python manage.py makemigrations --check --dry-run
python manage.py spectacular --file <runner-temporary-directory>/openapi.yaml --validate --fail-on-warn
```

Results: **185 passed, 0 failed, 0 skipped** (26.18 s): 99 baseline + 86 new. Ruff passed; 85 Python files formatted; Django database checks passed; no migration drift; strict schema validation passed. An initial negative-audience test fixture was corrected to sign independently because SimpleJWT's encoder overwrites aud from configuration; the resulting wrong-audience JWT is genuinely rejected. New login-error expectations use the existing shared `authentication_failed` code rather than an invented code. No existing test was weakened or skipped.

Security coverage includes invalid/duplicate/mismatched/privilege-escalating registration; generic login; unverified/inactive/suspended policy; signature/algorithm/audience/expiry/type/session checks; refresh replay/concurrency; fixed lifetime; current/legacy/global logout; session ownership/deletion/expiry; direct password changes; digest-only email challenges; expired/reused/wrong-purpose/retarget attempts; resend/concurrent resend; SMTP failure enumeration response; password reset/global revocation; public/private profile fields/edit protection; admin token privacy/email/status changes; rate limits and forwarded-IP spoofing; signing/lifetime/rate configuration failures. Dependency-outage email tests simulate SMTP failure, while JWT verification, PostgreSQL locking/constraints and business workflows are real.

Further executed commands:

```bash
# Local file loading is automatic only with development settings:
.venv/bin/python scripts/bootstrap.py
DJANGO_SETTINGS_MODULE=nocta.settings.test .venv/bin/python manage.py spectacular --file /tmp/nocta-m2-final.yaml --validate --fail-on-warn
.venv/bin/python manage.py runserver 127.0.0.1:8003 --noreload
```

Bootstrap applied accounts.0002_authsession successfully and preserved the existing cache table/database. An HTTP urllib smoke against the fresh server completed registration→email verification→case-insensitive login on two devices→own-profile edit→session list→refresh/replay rejection→current logout/other-device survival→reset/global revocation→new-password login→deactivation. It used dev console email captured privately, never external mail or printed credentials. Test accounts were deactivated afterward.

The scratch upgrade used psycopg to create a uniquely named database, `manage.py migrate accounts 0001 --noinput`, inserted a User/profile marker through the unchanged model manager, ran `manage.py migrate --noinput`, and asserted the marker remained and AuthSession was empty. Real PostgreSQL was used throughout; no SQLite substitute or data reset.

Parsed baseline/final OpenAPI comparison retained **all 65 M1 operations** and found exactly five new paths. All 53 existing non-auth/own-profile operation definitions were identical. The existing 68 documented method/path regression check also passes. Account schema differences are optional confirmations, explicit input bounds, new session metadata/actions and security documentation. HTTP smoke plus all preexisting product regressions pass. Git whitespace, documentation links/JSON examples and unchanged out-of-scope/history/dependency files were checked before commit.

## Outstanding limits and stop condition

No incomplete M2 functional requirement remains for the verified environment. External production SMTP deliverability, separate signing-key provisioning/rotation, real TLS/ingress deployment, staff MFA/perimeter limits and load testing require deployment work. Shared-cache DRF throttling is approximate; NAT users share budgets. Synchronous SMTP can leak timing differences and needs resend after a delivery/crash failure; there is no durable email outbox. Raw legacy OutstandingToken fields are hidden but not scrubbed from historical storage. Session/challenge retention requires policy; expiry is enforced without cleanup. Current-session JWT revocation does not revoke existing 60-second account-version playback tickets; global revocation does. Already authorized/in-flight requests/bytes are not recalled. Public email changes/device fingerprinting are deliberately unimplemented.

The backend is ready for review and explicit Milestone 3 authorization. **Milestone 3 has not been started. Stop here.**
