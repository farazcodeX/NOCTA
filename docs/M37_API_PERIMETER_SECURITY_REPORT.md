# M37 API perimeter security

M37 verifies each trusted forwarding decision against the direct peer, replaces account throttle cache history with atomic PostgreSQL admission, and bounds ordinary API bodies while preserving file upload and playback behavior. This is local implementation and verification from M36, not a production release.

- Baseline and direct parent of M37 `e735f2ba8e1a68d7427eaffc2cb7249690c896ec`, tree `36ec641ae7ca54d7433afc18778e33b154640238`. M36's parent is `88f27ab0777f45f83f30d26fada6642368079c69`.
- Branch `feat/backend-m37-api-perimeter-security` in `/workspace/NOCTA-m37.c1mOQc/repo`. See the external post-commit receipt for the resulting commit, tree and exact file list.

## Findings and scope

| Priority | Confirmed baseline | M37 disposition |
| --- | --- | --- |
| P1 | The legacy configured hop count selected an XFF entry without proving the direct Django peer was a proxy. Django's forwarded scheme setting accepted a header based on an opt-in alone. The web port was unpublished, but same-network peers could still reach it. | Resolve one canonical client before Django security and DRF. Strip forwarding inputs until verified. Disable independent Gunicorn proxy-scheme handling. The real proxy identity and network exclusion remain operational gates. |
| P1 | DRF `SimpleRateThrottle.allow_request` calls cache `get` and later `throttle_success` calls `set`. Production DatabaseCache shares entries but does not serialize this decision. The baseline framework source was inspected. | The shared auth, account-operation, endpoint-selected identity and profile-write budgets now use PostgreSQL. Independent concurrent connections show exact results below. |
| P2 | JSON and form decoding could read the body without an appropriate ordinary-request bound. The only Nginx body limit was sized for audio uploads. | Bounded JSON and URL-encoded parsers and Django metadata limit use 1 MiB. Nginx adds a 1 MiB auth-only cap while preserving the general 101 MiB cap. Existing file handlers still stream larger file parts. Existing discovery, upload and playback budgets were preserved. |
| P2 | Django and the supplied proxy could emit duplicate nosniff/referrer headers. | Nginx emits its existing header policies once for proxied traffic. Django remains authoritative for its other security headers, including frame denial. |

No P0 issue was confirmed. M37 does not change account ownership, password recovery semantics, JWT/session revocation, playback ticket rules, media permissions, quotas, AppArmor or dependencies.

## Trust boundary and operator settings

The supplied single-host Compose places Nginx on the edge network with web. Web's port is unpublished. The backend network also reaches web, so membership alone is not proxy trust. Nginx replaces XFF with its socket client address and replaces the scheme with its actual scheme. It clears Forwarded, X-Real-IP, forwarded host, port and alternate scheme inputs. Django captures the direct peer separately and publishes only the normalized client identity to consumers via request metadata. Raw forwarded lists are removed before DRF resolves any throttle identity. Forwarded host is disabled.

Set `NOCTA_TRUSTED_PROXIES` to observed, stable Nginx socket peers, ideally individual addresses. The parser accepts IPs and dedicated CIDRs of at most 16 addresses. An empty value trusts no proxy. Production `NOCTA_TRUST_PROXY=true` requires a nonempty allowlist. `NOCTA_NUM_PROXIES` is a validated legacy input with no authority. Unknown or invalid direct peers collapse to one non-forwarded source. For a trusted direct peer, walk a bounded XFF chain from right to left to the first untrusted IP. Normalize IPv4, IPv6 and mapped IPv4. Missing headers, malformed/address-duplicate elements, fully trusted lists and conflicting alternate metadata fall back to the direct peer. Only an accepted chain with a single exact `http` or `https` value can affect Django's proxy scheme. WSGI cannot distinguish serialized duplicate header fields from a comma-separated chain. Every trusted ingress must overwrite untrusted copies or enforce a verified append policy.

The readiness path is HTTP-exempt on the private backend for the socket-local healthcheck. Other Django HTTP routes retain secure redirects. API bearer auth and browser admin session/CSRF paths remain separate. The configuration gate rejects unsafe cookie, scheme-trust, CORS and header settings. Production CORS permits only explicit HTTPS origins with credentialed CORS disabled. Secure/HttpOnly session cookies, secure CSRF cookies and SameSite policy remain checks. HSTS still requires owner approval for the real domains. Do not copy fixture addresses into an adopted topology. [Production configuration](PRODUCTION_CONFIGURATION.md)

## Atomic admission and failure behavior

Migration `accounts.0004_api_rate_bucket` creates an independent table with an HMAC primary key, hit count and indexed expiry. It changes no user, token or media data. A conflict update serializes each key using the PostgreSQL clock and starts a fixed window on its first admission. Multiple dimensions commit or roll back together in consistent key order. A saturated budget returns 429 with a bounded Retry-After, while a database failure returns generic 503 for protected operations. Rejected source requests cannot consume another dimension's quota. Unrelated requests retain their own policies.

Account-level behavior preserves M36. Login and registration use source, source-plus-username, and shared auth budgets. Recovery and verification keep independent source and recipient-email budgets. The lock-based issuance cooldown and earlier-link validity remain intact. Profile writes use a caller UUID-derived budget. Keys are purpose-separated HMACs using the existing Django secret. No raw IPs, usernames, emails or credentials are stored in the new table. Rotating that key starts new buckets and leaves old rows for expiry cleanup. Some legacy DRF scopes remain approximate and still use their existing cache keys. NAT sources still share source limits. Distributed sources, fixed-window boundary bursts, shared addresses and large floods still require owner-approved ingress protections.

Schedule `python manage.py prune_api_rate_buckets --limit 10000` outside request handling with the restricted runtime role. The command deletes one indexed, bounded batch of expired unlocked rows. Apply the migration and reapply runtime grants before starting updated web. The release checker inspects the necessary limiter privileges when run with `--database`. Choose a cleanup cadence and verify the queue of expired rows does not grow without bound.

## Evidence

With a disposable PostgreSQL 17.12 database, eight concurrent HTTP requests used eight independent PostgreSQL backend PIDs in each case. Test settings used locmem for existing DRF scopes. The account limiter used the real PostgreSQL table.

| Scenario | Configured operation/identity limit | Admitted | 429 |
| --- | ---: | ---: | ---: |
| Login, one source and one identity | 3 | 3 | 5 |
| Login, four sources and one identity | 1 | 4 | 4 |
| Login, one source and eight identities | 3 | 3 | 5 |
| Reset, eight sources and one recipient | 2 | 2 | 6 |
| Verification resend, eight sources and one recipient | 2 | 2 | 6 |

Admitted invalid logins returned generic 401. Admitted recovery requests returned generic 202. Each recovery case queued one delivery. Forged XFF values varied across all requests. Storage-failure, window replacement, transactional rollback, expiry cleanup and migration regressions exercised PostgreSQL. The multipart path handled 1,100,044 synthetic WAV bytes through a disk-backed temporary upload. Existing tests checked recovery link validity, generic login, reset and refresh revocation, ownership and playback renewals.

```sh
bash ../evidence/run-focused.sh tests/test_api_perimeter.py tests/test_auth_accounts.py tests/test_configuration.py tests/test_account_email_delivery.py tests/test_api_foundation.py::test_cors_is_explicit_without_cookie_credentials tests/test_security.py::test_auth_throttle tests/test_audio_pipeline.py::test_ownership_status_checksum_and_private_path_contract tests/test_playback_renewal.py
bash ../evidence/run-focused.sh tests/test_api_perimeter.py::test_existing_discovery_throttle_uses_the_same_trusted_source
bash ../evidence/run-focused.sh tests/test_api_perimeter.py::test_rejected_source_does_not_spend_recipients_recovery_budget tests/test_api_perimeter.py::test_limiter_storage_failure_is_generic_and_preserves_unrelated_reads
```

The first invocation had 191 passed, 0 failed or skipped in 37.56 s, exit 0. The discovery-only check had 1 passed, 0 failed or skipped in 5.53 s, exit 0. The exact underlying pytest commands use `/workspace/NOCTA/.venv/bin/python -m pytest -q -p no:cacheprovider --basetemp ../evidence/pytest-tmp` and the node IDs above. The harness logs pytest and teardown status separately. [Production configuration](PRODUCTION_CONFIGURATION.md)

The final rollback/storage-failure check had 2 passed, 0 failed or skipped in 6.34 s, exit 0. Disposable PostgreSQL, volumes and fixture storage were removed, with independent cleanup exit 0 in all three runs.

`bash ../evidence/check-proxy.sh` used the repository's pinned public Nginx image, the cached Django/Gunicorn userspace, a fresh PostgreSQL 17.12 database, a dedicated internal Docker network and a synthetic TLS certificate. The exact checked-in configuration passed `nginx -t`. The disposable runtime fixture used the same configuration with one Nginx worker. Direct forged HTTPS got 301. Trusted TLS got 200 with one nosniff/referrer header each and frame denial. Raw internal media got 404. Distinct fake IPs and different recovery identities from one real peer produced 202 then 429. An oversized auth Content-Length got 413 at the proxy. The first fixture startup hit a duplicate internal Docker IP allocation. The next run found that the nested auth route needed an explicit proxy upstream. The final corrected run and teardown both exited 0, and all test containers, the network, the volume and fixture paths were removed. The full production-topology and media HTTP drills were outside this focused run.

## Files changed

- `nocta/perimeter.py`, `nocta/settings/base.py` and `nocta/settings/production.py` implement the common forwarded-peer and scheme trust checks. `nocta/parsers.py` and `nocta/api.py` implement body limits and controlled API errors.
- `apps/accounts/models.py`, `apps/accounts/migrations/0004_api_rate_bucket.py`, `apps/accounts/throttles.py`, `apps/accounts/views.py` and `apps/accounts/management/commands/prune_api_rate_buckets.py` provide the atomic account budgets and maintenance command.
- `deploy/gunicorn.conf.py`, `deploy/nginx.production.conf`, `deploy/runtime.env.example` and `.env.example` align edge behavior and explicit operator inputs.
- `scripts/check_production.py`, `scripts/healthcheck.py`, `scripts/verify_deployment.py` and `scripts/verify_media_http.py` update release validation, local readiness and disposable harnesses.
- `tests/test_api_perimeter.py`, `tests/test_auth_accounts.py`, `tests/test_configuration.py` and `tests/test_security.py` cover actual storage semantics and existing compatibility. The authentication, production/development configuration and generated inventory documents describe operator changes.

Django system check, strict OpenAPI comparison and Compose render passed using the repository scripts. `manage.py makemigrations --check --dry-run` reported no changes against disposable PostgreSQL, and existing migrations applied to a fresh database. The configuration inventory was regenerated. Ruff and Git whitespace checks passed. No full suite, production test, production worker or AppArmor enforcement rehearsal ran.

## Acceptance

| Criteria | Status | Evidence |
| --- | --- | --- |
| AC-01, AC-13, AC-15 | PASS | Exact parent, preserved earlier checkouts, local single commit and clean worktree. No unrelated release gate changed. |
| AC-02–04 | PASS | Trusted and untrusted peer cases, malformed chains, IPv4/IPv6 normalization and common canonical identity in protected and existing DRF scopes. |
| AC-05–08 | PASS | Real PostgreSQL concurrent admissions, M36 identity and recovery preservation, derived keys, tested failure behavior. |
| AC-09 | PASS | Local application/configuration checks and disposable TLS proxy evidence. Adopted topology still requires operator validation. |
| AC-10 | PASS | Bounded body cases, legitimate disk-backed upload and playback renewal checks. |
| AC-11, AC-12, AC-14 | PASS | No added dependency or service. Focused tests passed. This report separates local results and production work. |

**M37 COMPLETE — LOCAL VERIFICATION PASSED**. No push, pull request, hosted CI, production access, deployment or infrastructure provisioning occurred. Adopted proxy peer identity, network reachability, real CORS/CSRF origins and perimeter policies, production limiter-table grants and cleanup scheduling remain production prerequisites. M34/M35 AppArmor kernel enforcement and denial testing remain unverified.
