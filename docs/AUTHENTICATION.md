# Authentication and account lifecycle — implemented Milestone 2

Built on `7df3494`, preserving `accounts.User`, existing URLs and all historical migrations. SimpleJWT5.5 remains the proven JWT implementation; no dependency or cryptographic primitive was added. See [account API](ACCOUNT_AND_PROFILE_API.md) for methods, permissions and examples.

## Identity and registration policy

Registration uses the existing Django User manager and password validators/hashers. Usernames and email addresses are lowercased by the registration serializer; existing case-insensitive PostgreSQL unique constraints are retained as the final concurrency guard. Unicode username validation and150-character limit remain Django's. Login accepts username case-insensitively, including existing mixed-case database usernames. It uses Django authenticate/check_password, not custom password comparison. Password input is bounded to128 characters and whitespace is preserved. Optional `password_confirm` must match when supplied; omission retains existing clients' compatibility. Protected/unknown fields remain ignored, not writable; no staff/verified privileges can be requested at signup.

Unverified users may log in and manage their profile/library metadata according to existing permissions. Verification is required by existing creator/upload operations; M2 does not change catalog/audio rules or implement a new publication gate. Login failures use the same generic401 for unknown, incorrect-password and inactive accounts. Registration intentionally reports unavailable username/email; it is not an account-enumeration-resistant endpoint.

Profile fields remain on User; no duplicate profile or second identity table exists. Public responses exclude email, quotas, flags, credentials and session data. `/me/` includes the account's own email/verification/quota metadata and allows only names, biography, privacy and avatar changes. Email/username/privilege changes are not public API capabilities. Read-only payload fields are ignored for compatibility. A secure public email-change workflow is deferred; admin email changes clear verification, consume challenges and revoke sessions.

## JWT configuration and claims

Only **HS256** is accepted. Issuer is `nocta`, audience `nocta-api`; SimpleJWT/PyJWT verifies signature, issuer, audience, expiration, token type and required library claims. APIs accept access tokens, never refresh tokens as bearer credentials. Access defaults10 minutes (configurable1–15); session/refresh absolute lifetime defaults7 days (configurable1–30). Rotation never extends the original session expiry. Token claims include user UUID, `sid` session UUID, account `version`, type, jti, iat, exp, issuer/audience and SimpleJWT's password-revocation fingerprint. No email, password or profile data is embedded.

`NOCTA_JWT_SIGNING_KEY` provides an independent environment-injected signing key (>=32 characters with basic diversity). Empty/unset retains Django SECRET_KEY for compatibility with existing settings; independently generated production key is strongly recommended. Neither key is hardcoded in application code. Production SECRET_KEY rules remain. Rotating the JWT key forces re-login for JWTs; rotating Django SECRET_KEY also affects sessions/challenges/playback signing. Coordinated rotation and secret delivery remain operator responsibilities.

## AuthSession model and validation

New additive `accounts.0002_authsession` creates UUID AuthSession with User FK/CASCADE, account token_version snapshot, SHA-256 digest of current refresh jti, created/updated/last-refresh timestamps, absolute expires_at and nullable revoked_at. A `(user,-created_at)` index supports listing; a DB constraint requires expiry after creation. No device fingerprint, IP, user-agent, raw password or bearer token is stored in this model. `last_used_at` means issuance/last successful refresh, not every API read.

Authentication checks the active User, password fingerprint, account token_version and an owned, unrevoked, unexpired session row on **every new JWT-authenticated request**. Refresh also checks the stored jti digest. Rows are authoritative; no per-process session cache can continue accepting a revoked session. There is no access-token grace period after the revocation transaction commits, apart from requests whose authorization already completed. This is stateful JWT authentication with an extra database lookup, intentionally trading some throughput for revocation.

Session issuance locks User and rechecks password/status after credential validation. Refresh mutations lock User then AuthSession, revalidate the raw token under the lock, blacklist its old jti, rotate with SimpleJWT methods, retain the absolute expiry, and update its stored digest. Parallel uses have a single winner. Old refresh reuse is rejected401 but does **not** automatically revoke the winning session: replay-triggered family termination would break existing behavior and let possession of an old token cause denial of service. Stolen current refresh credentials remain usable until consumed, expiry or revocation; this is a bearer-token limitation, not a claimed theft detector.

SimpleJWT's OutstandingToken/BlacklistedToken are retained for interoperability and expiry cleanup, but our issuance/rotation/blacklist methods clear the raw `token` column in the same transaction. Jti and expiry metadata remain. Older rows may still hold historic token strings; admin never renders those strings. No token backfill or source token extraction is needed for session migration.

## Logout and device sessions

- `POST auth/logout-current/`: revoke session identified by the authenticated access token; no client-supplied user/session identity is trusted. Other sessions survive.
- `POST auth/logout-all/`: increment account token_version and mark all session rows revoked.
- Existing `POST auth/logout/` with `{refresh}` **keeps its account-wide semantics**, validates refresh ownership, blacklists it, and revokes all. Do not silently switch existing clients to current-device logout.
- `GET me/sessions/`: paginated active sessions owned by the caller, exposing dates/ID/current flag only. `DELETE me/sessions/{id}/` revokes an owned session; another owner's ID gives404. Repeating an owned deletion is204 if caller still has a valid session.

Session revocation blocks both access and refresh immediately for subsequent JWT checks even if the outstanding token is not individually blacklisted. Global revocation also invalidates existing account-version-scoped playback grants. **Individual session revocation does not revoke already issued legacy playback tickets**, which remain bounded by their existing60-second lifetime and account policy; no streaming changes were introduced in M2. Delivered bytes and in-flight requests cannot be recalled.

Existing suspension uses is_active=false and token_version increments; deactivation additionally consumes all account challenges. Reset revokes every session and changes password. Direct administrative password changes are also rejected through SimpleJWT's password fingerprint on access/refresh. Admin status/email changes revoke sessions; session revocation actions use standard model permissions and record Django admin change entries. Staff MFA remains later hardening.

## One-time verification and password reset

AccountChallenge stores a SHA-256 digest, purpose, expiry, user association and
consumed flag. The durable delivery worker derives the purpose-separated HMAC
token from the stored challenge and account. Django handles password validation
and hashing. TTL is configurable from 60 to 86400 seconds and defaults to 3600.
Confirmation accepts bounded URL-safe token input and resolves account and purpose
from its digest. Client-provided identity fields have no effect.

Public issuance locks the user, coalesces requests for the same purpose within
one minute and preserves the expiry of earlier links. Consumption locks the user
before the challenge and rechecks eligibility and expiry. A successful confirmation
consumes every live challenge of that purpose. Wrong purpose, expiry, reuse,
unknown token and inactive account are rejected. Verified, unknown and inactive
verification requests receive the same 202 response as eligible requests.

M13 queues email intent in the same transaction as the challenge. A separate
worker uses the configured Django email backend. The request retains its generic
202 response and performs no SMTP work. See [Account email delivery](EMAIL_DELIVERY.md)
for token derivation, retry, worker recovery and operations.

Reset confirms a strong new password, invalidates the challenge and all sessions, and allows login only with the new password. Optional password confirmation follows registration compatibility. Known/unknown/inactive reset requests share status/message. Database work can still differ between eligible and ineligible requests. The existing throttles still apply.

## Rate limits, privacy and operations

The shared auth budget remains 20/hour by default and is configurable with
`NOCTA_RATE_AUTH`. Login and registration use a source budget and source-plus-username
budget. Requests from one source do not spend a user's login budget at another
source. Recovery and verification add a cross-source, normalized email budget
to limit messages to a recipient. Throttle identifiers are selected by each
endpoint and use HMAC digests for account values. Confirmation and session security
operations retain their existing budgets. Refresh uses its source budget and
session validation. Authenticated profile PUT and PATCH add a principal-scoped
30/hour budget configurable with `NOCTA_RATE_ACCOUNT_PROFILE`. Reads retain their
existing rate limits.

Django resolves one client identity using the socket peer and an explicit
`NOCTA_TRUSTED_PROXIES` allowlist. The old hop-count setting grants no trust.
Account routes and profile writes share atomic PostgreSQL counters across
workers. Each HMAC-keyed counter has a fixed window beginning on its first
admission. An entire multi-key account decision rolls back if any budget
is exhausted or cannot be evaluated because of a database failure.
Other DRF cache-backed limits remain approximate. Shared addresses still
share source budgets. See [M37](M37_API_PERIMETER_SECURITY_REPORT.md) for
database cleanup, topology and deployment prerequisites.

All auth, session and own-profile responses use no-store. Existing safe JSON logging omits URLs/messages/bodies/tracebacks; console-mail dev output, Django debug pages, third-party output and ingress/Gunicorn access logs require separate protections. Never copy tokens into issue reports.

Expired/revoked sessions are rejected at read time; no cleanup process is required for correctness. Schedule SimpleJWT `flushexpiredtokens` for blacklist retention, then adopt an approved session/challenge retention policy before purging history. No automatic personal-data deletion policy was invented in M2.

## Upgrade and limits

Run the additive migration before new web processes. **Pre-M2 JWTs lack session IDs and the new issuer/audience and will be rejected; require re-login at rollout.** Existing user rows, passwords, verification state, challenge digests and domain data are preserved. Do not roll old and new auth validators together: drain/restart old processes so they cannot bypass session checks. Rolling back schema after creating sessions destroys those rows and requires re-login; do not downgrade a live database casually.

External SMTP deliverability, credential rotation, real TLS, staff MFA, perimeter protections and load testing remain production tasks. The verified scope is working account flows, real PostgreSQL constraints/concurrency, JWT validation and documented compatibility. No Milestone 3 feature is implemented here.
