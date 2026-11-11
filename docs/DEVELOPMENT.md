# Development and operational foundation

Implemented in Milestone 1. This runbook supplements the original Milestone 0 documents without relabeling future designs as implemented.

## Configuration precedence and file format

`manage.py` and bootstrap default to development settings; WSGI/ASGI default to production. `DJANGO_SETTINGS_MODULE` injected into the process overrides those defaults. Only `nocta.settings.development` reads `.env`, before importing base settings. Existing process variables, including intentionally empty variables, take precedence. Production/test never silently borrow a local development secret. The local file's `DJANGO_SETTINGS_MODULE` entry does not switch a settings module that has already been selected.

Supported local file format: UTF-8 KEY=value, optional `export`, single/double quoted values, comments, empty values and blank lines. Quote spaces and `#` inside values. Duplicate keys, malformed quotes and invalid lines fail with a line number but no value. There is no shell evaluation, `$VAR` expansion, escape decoding beyond shell-style token parsing, or multiline value support. Use externally injected environment variables for more complex secrets. Parse errors do not partially load the file. Do not source an untrusted environment file as shell code.

`scripts/init_env.py` uses exclusive creation with mode 0600 from the first write. It never overwrites existing files or symlinks. `.env` and `.env.*` are ignored by Git and Docker build context; `.env.example` is the deliberate safe exception. Do not place production credentials in source, screenshots, logs or command arguments.

## Settings and supported variables

Base settings contain shared apps, middleware and DRF conventions. Development explicitly enables DEBUG and console email. Test settings retain a dedicated fake secret default, in-memory email/cache, fast test-only hashing and disabled global throttles. Production fixes DEBUG false, enforces restrictive settings and uses SMTP. Never run the test settings publicly or describe its hashing as production security.

| Variables | Semantics |
|---|---|
| `DJANGO_SETTINGS_MODULE` | Explicit module for deployment/commands; production default for WSGI/ASGI, development for manage/bootstrap |
| `DJANGO_SECRET_KEY` | Required outside test defaults; production requires >=50 characters, basic diversity and no Django insecure prefix; generate securely, rotate with a session/grant plan |
| `DJANGO_ALLOWED_HOSTS` | Comma-separated trimmed hosts; local defaults localhost,127.0.0.1; production explicit, nonempty and no wildcard/scheme/port |
| `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_HOST` | Existing local DB/user/host defaults retained; production requires explicit nonblank values for password-based deployment |
| `POSTGRES_PORT` | Integer 1–65535, default5432 |
| `POSTGRES_CONNECT_TIMEOUT` | Positive seconds, default5; bounds connection establishment, not all query execution |
| `POSTGRES_CONN_MAX_AGE` | Nonnegative seconds, default60; connection health checks enabled; test override0 |
| `POSTGRES_SSLMODE`, `POSTGRES_SSLROOTCERT` | Supported libpq TLS modes, default prefer locally; optional CA path; use verify-full+trusted CA for remote production |
| `CORS_ALLOWED_ORIGINS` | Exact comma-separated origins, no paths/wildcards; default empty, HTTP/HTTPS in development, HTTPS only in production |
| `CSRF_TRUSTED_ORIGINS` | Separate explicit browser origins for CSRF policy; same origin validation, not inferred from CORS |
| `NOCTA_MEDIA_ROOT`, `NOCTA_STATIC_ROOT` | Optional paths, default var/media and var/static; protect private media, collect static separately |
| `NOCTA_DELIVERY` | local or nginx; production requires nginx and a properly configured internal media location |
| `NOCTA_TRUST_PROXY` | Boolean, defaultfalse; production trusts X-Forwarded-Proto only after explicit enablement |
| `NOCTA_LOG_LEVEL` | DEBUG/INFO/WARNING/ERROR/CRITICAL, defaultINFO; format still omits unsafe fields |
| `NOCTA_MAX_AUDIO_BYTES`, `NOCTA_MAX_AUDIO_SECONDS` | Positive limits, existing defaults100MiB and3600s; M1 changes parsing errors only, not audio behavior |
| `EMAIL_HOST`, `EMAIL_PORT`, `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD`, `DEFAULT_FROM_EMAIL`, `EMAIL_USE_TLS` | Existing SMTP configuration, port587 by default, TLS true; dev/test backends override delivery |

Booleans accept 1/0, true/false, yes/no, on/off case-insensitively. Malformed integers, TLS modes, booleans and origins raise named configuration errors without values. There is intentionally no generic DEBUG environment override that can accidentally enable production debug mode. UTC, timezone-aware timestamps and internationalization remain enabled.

## PostgreSQL and initialization

Use PostgreSQL17 locally/CI; no SQLite fallback exists. Compose's database service remains bound to loopback, password-authenticated and volume-backed. `docker compose up -d --wait db` uses existing `.env` credentials. Changing `.env` does not change the password already stored in an initialized PostgreSQL volume: perform an explicit authorized database credential rotation rather than deleting the volume.

```bash
uv run python scripts/bootstrap.py
```

The bootstrap runs `check --database default`, `migrate --noinput`, `createcachetable`, then provisions private media. Existing model migrations run in their original order; no historical migration or custom User switch is introduced. Repeat invocation preserves rows/cache. Do not auto-run concurrent release migrations from every web worker. The full-container development workflow is:

```bash
docker compose build web
docker compose up -d --wait db
docker compose run --rm web python scripts/bootstrap.py
docker compose up -d web worker
```

Native bootstrap and startup were verified in M1; the complete container image build and Nginx deployment were not rerun. `compose.yaml` and Dockerfile are unchanged. When networked container builds require the managed environment CA, use the Dockerfile's existing proxy_ca secret; never disable TLS verification. For production, inject the production module and settings into the one-off release command, then run collectstatic, migrations and cache initialization before starting the already existing Gunicorn command.

Local/CI roles may create test databases. Production application role must be restricted to application reads/writes and sequence use; a separately controlled schema-owner/migration role runs release migrations. Provisioning those roles is an operator task, not an M1 database privilege change. Default PostgreSQL Read Committed and Django autocommit remain; ATOMIC_REQUESTS is explicitly false so decoders/file transfer never get request-wide transactions. Existing atomic services and row locks remain untouched. Size total web+worker connections below DB capacity; use a pooler only after measured need. ASGI entry point is available, but current deployment remains WSGI; an ASGI deployment should use connection age0 and separate concurrency/server validation.

Keep existing indexes/constraints. Potential later optimizations: visibility/owner listing paths, JSON-tag containment indexes, job-claim indexes and moderation queue ordering after EXPLAIN measurements. No unrelated query/index changes were made.

## API compatibility, CORS and probes

DRF authentication, permissions, URL versioning, pagination20/max100, filters, errors and OpenAPI generation remain configured as before. Existing authentication/product workflows are preserved, not reimplemented. New generic Django handlers return JSON for API-level400/403/404/500 outside DRF when DEBUG false; admin retains Django behavior. Known DRF exceptions still preserve field-level details. Unexpected failures are not exposed as decoder/SQL/stacktrace output in production.

CORS is restricted to `/api/`, with exact origins, no wildcard and no cross-origin cookie credentials. Bearer Authorization preflight remains supported by django-cors-headers defaults. Session admin still requires CSRF; CORS is not access control. Configure actual origins, not a hardcoded future frontend address.

Health's successful JSON remains stable. Operational probes deliberately bypass user authentication/throttles so invalid JWTs or an uninitialized throttle cache cannot break process liveness. Legacy `/health/` probes PG and now fails with generic503 rather than an unhandled DB error. `/health/live/` never touches DB/cache; `/health/ready/` checks DB and local private-media access. Probes do not reveal which dependency failed. Use the bootstrap and normal Django migration checks for schema/cache readiness; the probes do not certify them. Production HTTPS redirects apply to probes too; configure the ingress to send proper scheme or perform HTTPS checks rather than adding an insecure redirect exemption.

## Logging and production limits

Request middleware generates a new 32-character request ID (untrusted inbound IDs are ignored), adds X-Request-ID, and emits method/status/time. JSON formatter suppresses free-form messages, request URLs/bodies, exception messages and tracebacks for Django/application logs because they can contain playback tickets or credentials. Non-request errors identify logger/severity/exception class where available. This sacrifices stacktrace detail; restricted, scrubbed error aggregation is later production work. Do not log secrets yourself or assume this formatter secures third-party output or stdout. Gunicorn/ingress access logs require their own query-string redaction; Django development exception pages and console mail are local-only and can contain sensitive information.

Production requires nonblank DB configuration, strong secret, explicit hosts, HTTPS CORS/CSRF origins and nginx delivery. Secure cookies, SSL redirect, HSTS and no-referrer are configured. Enable proxy trust only when ingress overwrites forwarded headers and direct backend access is blocked. Keep an internal media alias; no public media directory. Choose HSTS include-subdomains/preload only after checking domain ownership and operational implications (baseline settings retained).

These are foundation checks, not a full security deployment. Outstanding: staff MFA/roles, private Nginx integration, upload sandboxing/actual-byte reconciliation, secret rotation/storage, scheduling cleanup, monitoring/alerts, backup+restore drills, legal retention and CDN/object storage controls. Production database TLS/server authorization, full image build and real HTTPS ingress were not certified by M1.

## Milestone 2 account configuration

Run `uv run python scripts/bootstrap.py` before starting M2 processes; migration accounts.0002_authsession only creates the session table/index/constraint and preserves existing User/domain data. Require re-login for all pre-M2 JWTs and drain old processes during rollout; old validators lack session revocation checks. Never reset a database or rewrite accounts.0001 to install sessions.

| Variable | Default / accepted values |
|---|---|
| NOCTA_JWT_SIGNING_KEY | Empty/unset inherits SECRET_KEY; independently generated production key recommended; supplied key >=32 characters with basic diversity |
| NOCTA_JWT_ACCESS_MINUTES |10;1–15 |
| NOCTA_JWT_SESSION_DAYS |7;1–30 absolute, refresh does not extend |
| NOCTA_CHALLENGE_TTL_SECONDS |3600;60–86400 |
| EMAIL_TIMEOUT |5;1–30 seconds for SMTP |
| NOCTA_NUM_PROXIES |0; nonnegative trusted ingress count, never trust arbitrary forwarded headers |
| NOCTA_RATE_AUTH |20/hour shared IP budget |
| NOCTA_RATE_ACCOUNT_REGISTER |10/hour |
| NOCTA_RATE_ACCOUNT_LOGIN |20/hour |
| NOCTA_RATE_ACCOUNT_REFRESH |120/hour |
| NOCTA_RATE_ACCOUNT_RESET |5/hour |
| NOCTA_RATE_ACCOUNT_VERIFY |5/hour shared verification request/resend |
| NOCTA_RATE_ACCOUNT_SECURITY |60/hour confirmations/session operations |

Rates use a positive integer followed by `/second`, `/minute`, `/hour` or `/day`; combined budgets use the strictest current limit. Operation limits use IP, plus HMAC-normalized username/email where provided. The existing database cache must be initialized in dev/prod; locmem is test-only. Keep proxy count0 until trusted ingress header rewriting is configured. Own-profile reads/edits retain existing global user limits; auth/session endpoints have explicit sensitive-operation limits.

Dev console and test locmem email backends remain. Production SMTP requires EMAIL_HOST/PORT/USER/PASSWORD, TLS and sender configuration injected securely; no provider credentials were requested/committed. SMTP failures receive generic202 and safe logging; users resend because no durable email queue is implemented. Never expose dev console mail/debug output publicly. Schedule `flushexpiredtokens` for SimpleJWT metadata and choose session/challenge retention before purging those rows; expiry checks do not depend on cleanup.

New account tests run through the same `scripts/check_backend.py` command; no new dependency/install step is needed. API examples and detailed rollout/revocation limitations: [authentication](AUTHENTICATION.md) and [account/profile API](ACCOUNT_AND_PROFILE_API.md). Existing M1 production limits still apply; M2 is not production deployment certification.

## Milestone 4 worker and media verification

Install Linux packages `ffmpeg bubblewrap util-linux`, then use the existing bootstrap. Linux must allow unprivileged user namespaces. Run `uv run python scripts/check_backend.py`; tests use real synthetic audio/isolated decoders and fail if isolation is unavailable. A runner itself inside a restrictive sandbox may need its normal trusted execution context to create namespaces. No tests skip that boundary.

Start the separate worker with `uv run python manage.py process_audio` or `docker compose up worker` after building web. Compose uses the scoped media seccomp policy, read-only root, private media volume and /tmp tmpfs; see deploy/README.md. Keep the media root private and apply database migrations before workers.

Run `uv run python scripts/verify_media_http.py` for real Nginx integration (Docker, CREATE DATABASE permission, FFmpeg/Bubblewrap required). It uses temporary private storage and a scratch PostgreSQL database, then removes its resources. API and Nginx connect through a mounted Unix socket so Docker's host networking arrangement is irrelevant. No production data or credentials are printed.

Schedule `cleanup_media --dry-run` before enabling hourly `cleanup_media`; run `reconcile_media` periodically and inspect mismatches before `--repair`. Monitor free space and worker queue age in addition to staff media/health heartbeat. Environment defaults are in .env.example; adjust upload/status throttle for polling frequency. HTTPS, backups, capacity monitoring, patched decoders and query-string-safe logging remain deployment responsibilities. No object storage/CDN or frontend is included.

Before deployment, run `docker compose run --rm --no-deps --entrypoint python worker scripts/verify_decoder_runtime.py` against the built image to confirm actual sandboxed probing, MP3 encoding, output probing and waveform decoding work with the host security policy. This smoke check requires no database and fails on missing isolation.

CI runs pytest inside the production Debian image with the worker's scoped seccomp
policy, dropped capabilities and read-only root. Host-runner namespace policy can
otherwise leave every decoder job queued, causing cascading playback failures.
The container first runs the real decoder smoke check; isolation failures fail CI.
The locked Python 3.12 test dependencies are mounted read-only from `uv sync`.
PostgreSQL is reached through the service container's network namespace. No tests
are skipped and no host AppArmor/sysctl protections are disabled.
The Docker `ci` stage additionally installs python3-minimal for the sandbox
isolation regression. The default `production` stage retains the original runtime.

## Milestone 5 implementation update

M5 adds pg_trgm and functional indexes; migration role must have CREATE EXTENSION privileges or pg_trgm must be provisioned by the DBA. Apply migrations before serving the new routes. Run scripts/verify_search_plans.py against local PostgreSQL to inspect synthetic3000-track EXPLAIN ANALYZE/BUFFERS plans; inserted fixtures roll back. This is query-plan evidence, not load testing. Schedule cleanup_discovery daily after inspecting --dry-run. NOCTA_RATE_DISCOVERY and NOCTA_RATE_PLAYBACK_EVENT tune approximate DRF throttles; hard playback budgets are separate. See SEARCH_API.md.

## Milestone 6 implementation update

M6 adds social migrations and safe canonical-offset backfill. Run bootstrap/migrate before serving new endpoints. Existing Python/PostgreSQL stack and CI decoder policies remain. Review NOCTA_RATE_SOCIAL_* variables in .env.example. Notifications/activity have no new worker/scheduler; they commit transactionally. Historical notifications have no automatic deletion policy. Follow the complete native check, CI-stage container and real Nginx checks documented in MILESTONE_6_REPORT.md.

## Moderation development (M7)

Run `uv sync --frozen`, bootstrap normally, then
`uv run python manage.py setup_moderation_roles`. No staff members are created or
automatically promoted. See STAFF_SECURITY.md before granting staff access. Every
staff session needs MFA, including Django Admin. Run
`uv run python manage.py expire_enforcement` periodically to record elapsed actions;
query-time expiry is immediate. Evidence holds have conservative retention: monitor
capacity, preserve backups, and obtain legal approval for a release policy.

The complete check workflow remains `uv run python scripts/check_backend.py`.
Native decoder tests need execution outside the surrounding command sandbox so the
application can establish its own Bubblewrap namespaces; never disable the decoder
sandbox. The inherited hardened container and real Nginx helper remain supported.


## Final Milestone 8 integration

The final architecture, production/recovery/security status and external launch gates are
recorded in FINAL_MILESTONE_8_REPORT.md and PRODUCTION_RELEASE_CHECKLIST.md.
The generated FINAL_API_REFERENCE.md/openapi.json and REACT_INTEGRATION_GUIDE.md are the
current contract; earlier milestone reports remain historical evidence. M8 adds restricted
DB roles, encrypted recovery, offline MFA provisioning, private operations checks and
ordered moderation/audit indexes without replacing prior application functionality.
No React/frontend development is included.
