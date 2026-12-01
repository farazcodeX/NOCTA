# M36 identity and API security

M36 fixes cross-source login throttling, public recovery link invalidation and stale profile writes. It also bounds recovery email issuance, adds an account-scoped profile write budget, and records credential-free security events. The existing AppArmor and dependency release gates remain open.

## A. Identity architecture

| Endpoint group under `/api/v1/` | Identity, authorization and lifecycle |
| --- | --- |
| `auth/register` and `auth/login` | Registration uses the Django user manager, password validators and case-insensitive uniqueness. Login takes a username and password, uses Django authentication and issues SimpleJWT credentials. An unverified user can still authenticate under the existing product policy. |
| `auth/refresh` | SimpleJWT checks signature, algorithm, issuer, audience, type and expiry. The account UUID, session UUID, password fingerprint, account version and current refresh JTI must match. Rotation locks User then AuthSession, invalidates the old refresh and retains the absolute expiry. |
| `auth/password-reset`, `auth/verification` and `auth/verification/resend` | Public request endpoints preserve their generic 202 body and no-store header. Only eligible accounts queue mail. The outbox derives a purpose-separated HMAC token, while the challenge row stores a digest, account, purpose, expiry and consumed state. |
| Recovery and verification `confirm` endpoints | Resolve the account from the token digest and expected purpose. User and challenge locks serialize expiry checks, password changes, verification and consumption. A successful reset validates and hashes the new password and revokes existing sessions. |
| `auth/logout`, `logout-current`, `logout-all`, `deactivate`, and `me/sessions` | Require an authenticated owner. Legacy logout remains account-wide. Explicit device routes target owned sessions. Deactivation checks the password and consumes challenges. There is no public email-change or authenticated password-change API. Existing admin email changes clear verification, consume challenges and revoke sessions. Administrative password changes are checked through the password fingerprint. |
| `me`, public profiles, notifications and moderators | Own mutations derive the principal from the request. Public reads filter visibility. Notification detail and bulk mutation scope the queryset to the principal. Staff operations require authorization and existing step-up rules. |
| Playback | A separately signed ticket with existing session, track, visibility, expiry and renewal constraints. M36 made no playback changes. |

The browser admin uses Django sessions, its existing OTP requirements and CSRF. Application APIs use bearer credentials. The access path checks authenticated user and live session state against PostgreSQL rather than a local token cache.

## B. Confirmed findings and fixes

| Priority | Finding and practical exposure | Fix and evidence |
| --- | --- | --- |
| P1 | The public login throttle shared a username budget across sources. Invalid requests could use a target's budget before the legitimate login arrived from a different source. | Combine source and normalized username for login and registration identity keys. Existing source budgets remain. A deterministic test exhausts one source, authenticates the same account from another, then verifies expiry restores access from the first source. |
| P1 | Public reset and verification requests consumed all earlier challenges for the address. Repeated public requests could invalidate a link already delivered to its intended owner. | Public resends preserve earlier expiry. Within one minute, the same account and purpose share one issuance under the existing User lock. After the interval an eligible resend can create a new challenge. Successful confirmation consumes all challenges for that purpose. Concurrent requests produced one delivery and concurrent consumption had one winner. A new test confirms the earlier link still works after a later resend. |
| P1 | The own-profile serializer used a full model save. A profile writer with an older authenticated snapshot could overwrite credential, email, status, quota or revocation updates that committed after authorization. This matters when an in-flight request overlaps reset, revocation or deactivation. | Save only validated writable profile fields. A deterministic stale-snapshot test commits newer security state first, then verifies an in-flight profile edit preserves it. Existing protected-field and profile tests passed. |
| P2 | Recovery rate keys preferred a client-supplied username even though the view selects the account by email. This allowed extra payload fields to select the wrong cross-source mail budget. | Each route specifies the actual identity field. Recovery HMAC keys use email only, and the PostgreSQL cooldown also bounds issuance independently of cache admission. Tests verify the cooldown and email-key budget. |
| P2 | Profile edits had only the general authenticated request budget. | Authenticated PUT/PATCH add a principal-scoped budget, default 30/hour. GET retains its existing read policy. A 429 changes no profile fields and does not affect a second account on the same address. |

No P0 issue was confirmed. Login, password reset and verification remain intentionally generic in their public failure or acceptance envelopes. Registration keeps its established duplicate-identifier availability response, which remains an enumeration surface by product contract. Neither login nor recovery is asserted to be constant-time. Outstanding operational P2 items include per-source sharing behind NAT, different abuse opportunities from distributed sources, timing differences for eligible recovery and production ingress/limiter validation. The app applies no new account lockout or credential-attempt penalty.

## C. Abuse controls and telemetry

The configured default production cache is Django DatabaseCache shared by web workers. DRF's cache history read and write are separate operations, so its counts are approximate under concurrency. Tests used local-memory cache and PostgreSQL for identity state. Only the recovery issuance cooldown was verified using the database's User lock. It does not depend on the throttle race outcome. Owner-approved perimeter protection and validation of the trusted forwarded address chain remain release work.

Source, operation and identity scopes remain differentiated. Recovery and verification each retain their network and cross-source email budgets. Login and registration use network plus source-and-username keys. Profile writes use an HMAC of the authenticated UUID, and raw account identifiers and credentials do not enter the new cache keys. Read, refresh, confirmation and unrelated API budgets retain their established behavior.

Only fixed login acceptance/rejection, reset completed and verification completed codes are added to the existing safe formatter. The generic request event already captures 429 outcomes. Tests check that auth and recovery events contain no passwords, username, email, JWTs or recovery token. No account eligibility event is emitted for public request processing.

## D. Authorization and compatibility

Tests covered owned sessions and foreign-session denial, foreign refresh rejection, profile field injection, private profiles, notification detail and bulk ownership, and staff API authorization. Recovery confirmations bind to the account resolved from the token, even if an extra client user ID is supplied. Expired, wrong-purpose, tampered, consumed and replayed credentials are rejected. Deactivation, reset, logout, refresh replay and playback renewal checks passed. The wire schemas and response shapes are unchanged. Public resends now leave existing links valid until their original expiry or a successful same-purpose confirmation. More than one unexpired link can coexist after a resend. This preserves an earlier link's original validity window without extending it. The delivery text no longer tells recipients to choose the latest token.

## E. Verification

The following used `DJANGO_SETTINGS_MODULE=nocta.settings.test` with synthetic credentials, Django locmem email, the established test interpreter and fresh disposable PostgreSQL 17.12. The database bound to loopback only. No test used a real email service.

```sh
/workspace/NOCTA/.venv/bin/python -m pytest -q -p no:cacheprovider --basetemp ../evidence/pytest-tmp tests/test_auth_accounts.py tests/test_accounts.py tests/test_account_email_delivery.py tests/test_playback_renewal.py tests/test_social_milestone.py::test_notifications_ownership_read_bulk_dismiss_and_visibility tests/test_moderation_security.py::test_staff_api_permissions_and_auditor_read_only tests/test_security.py::test_auth_throttle tests/test_security.py::test_delete_releases_quota_and_queues_storage_cleanup tests/test_upload_concurrency.py
/workspace/NOCTA/.venv/bin/python -m pytest -q -p no:cacheprovider --basetemp ../evidence/pytest-tmp tests/test_auth_accounts.py::test_admin_cookie_login_requires_csrf tests/test_configuration.py::test_production_defaults_are_restrictive_and_env_driven
/workspace/NOCTA/.venv/bin/python -m pytest -q -p no:cacheprovider --basetemp ../evidence/pytest-tmp tests/test_security.py::test_avatar_and_artwork_permissions tests/test_notifications_m8.py::test_preferences_defaults_strict_schema_and_independent_sessions tests/test_notifications_m8.py::test_read_all_cutoff_ownership_and_idempotence
```

- Identity, email and directly affected security regressions exited 0 with **128 passed**, 0 failed or skipped in 26.49 s. Includes six M30.7 concurrency cases.
- Admin CSRF and production cookie configuration exited 0 with **2 passed**, 0 failed or skipped in 6.32 s.
- Avatar handling and notification preference/bulk ownership exited 0 with **3 passed**, 0 failed or skipped in 5.69 s.
- Each database container, volume and pytest scratch tree was removed. The harness recorded pytest and teardown exit 0 independently for all three invocations.
- `/workspace/NOCTA/.venv/bin/python manage.py check` exited 0 without issues. `/workspace/NOCTA/.venv/bin/python scripts/export_openapi.py --check` exited 0. Ruff and Git whitespace checks passed.

## F. Release gates and Git

M36 tested application controls against disposable PostgreSQL and synthetic accounts. Live shared-cache/perimeter behavior under distributed abuse, ingress topology, and production email delivery were outside verification. AppArmor policy authoring remains complete, static deployment configuration verified, compile check not run because the parser is unavailable, kernel enforcement not verified and denial tests blocked by environment. Python and distribution dependency coverage from M35 remains incomplete. **NOCTA is not ready for production.**

Baseline `88f27ab0777f45f83f30d26fada6642368079c69` and branch `feat/backend-m36-identity-api-security`. The external receipt records the final commit, tree and exact paths. No push, pull request, hosted CI, production operation, deployment or live production configuration change occurred.
