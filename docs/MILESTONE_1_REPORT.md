# Milestone 1 implementation and verification report

Milestone: Django Foundation & Existing Backend Stabilization. Branch: `feat/milestone-1-django-foundation`, based exactly on Milestone 0 commit `69e00b4ac999f1593635f0801fe7295d7912e4f9`. The implementation commit accompanies this report; its exact hash and push result are recorded in the final delivery message. The original documentation branch is not modified.

## Pre-implementation assessment

All nine Milestone 0 documents were reviewed against project settings, app/model relationships and migrations, URL/view/serializer/permission foundations, dependency pins, tests, Compose/Dockerfile, CI and scripts.

Already correct: modular monolith with five meaningful domain apps; custom UUID `accounts.User` and swappable cross-app migration references; PostgreSQL with existing indexes/constraints; short service transactions; DRF versioning, filters, bounded pagination, permission defaults, error envelope and generated OpenAPI. Existing authentication, catalog, audio, social and moderation features were preserved despite belonging to later milestones in the new plan.

Needed modification: startup previously required manually exporting .env; numeric configuration failures were generic ValueErrors; local secret creation failed on rerun; production hosts/DB/origin validation was incomplete; Django-level routing/500 errors lacked the API error convention. Missing: isolated liveness/readiness, request correlation with safe logging, ASGI entry point, repeatable bootstrap/check runner and useful setup documentation.

Migration risks: replacing User or changing historical migrations would risk identity/FK compatibility. Neither was needed. No model, migration, schema, dependency manifest or lockfile changes were made. Operational changes are additive except deliberate configuration validation and health failure hardening, described below.

## Baseline evidence

Initial command loaded `.env` into the shell then ran bare pytest. Exported `DJANGO_SETTINGS_MODULE=nocta.settings.development` overrode pytest.ini, so development DB-cache throttling added queries: **46 passed, 1 failed** in the playlist query-budget test. This was a command/settings-selection problem, not a relaxed assertion or product fix. The correct baseline was reproduced before modifying source:

```bash
set -a
. ./.env
set +a
.venv/bin/pytest --ds=nocta.settings.test -q
.venv/bin/ruff check .
.venv/bin/ruff format --check .
DJANGO_SETTINGS_MODULE=nocta.settings.test .venv/bin/python manage.py makemigrations --check --dry-run
DJANGO_SETTINGS_MODULE=nocta.settings.test .venv/bin/python manage.py spectacular --file /tmp/nocta-m1-baseline.yaml --validate --fail-on-warn
```

Results: **47 passed, 0 failed** (12.96 s); Ruff passed, 72 Python files formatted; no migration changes; strict schema validation passed. None of the existing tests or assertions were edited.

## Files created or modified

| File | Change |
|---|---|
| `.dockerignore` | Exclude private .env variants from image context, retain safe template |
| `.env.example` | Complete safe environment template, required/optional settings and production notes |
| `.github/workflows/backend.yml` | Explicit test settings and Django database checks in CI |
| `.gitignore` | Ignore private .env variants, retain .env.example |
| `README.md` | Actual local setup, checks, probes, project structure and documentation links |
| `nocta/config.py` (new) | Strict no-evaluation local env loader, typed helpers and origin validation |
| `nocta/settings/base.py` | Trimmed lists, explicit CORS/CSRF defaults, PostgreSQL connection/TLS options, static path override, ASGI reference and safe logging |
| `nocta/settings/development.py` | Development-only local file loading with process-variable precedence |
| `nocta/settings/production.py` | Stronger secret/host/DB/origin validation, explicit proxy boolean and no-referrer policy |
| `nocta/asgi.py` (new) | ASGI application factory with production default; WSGI retained |
| `nocta/errors.py` (new) | Generic Django API400/403/404/500 JSON handlers, admin fallback preserved |
| `nocta/health.py` (new) | Existing PG health moved out of URL module; generic DB503, additive live/ready probes |
| `nocta/observability.py` (new) | Generated request IDs, timing/status metadata and JSON formatter without unsafe messages/URLs/tracebacks |
| `nocta/urls.py` | Register probes and API framework error handlers; product routes preserved |
| `scripts/init_env.py` | Exclusive private creation and safe repeated invocation |
| `scripts/bootstrap.py` (new) | Checks, migrations, cache table and private media directory; no data reset |
| `scripts/check_backend.py` (new) | Reproducible checks, safe local connection loading, explicit test settings and preserved exit status |
| `tests/test_configuration.py` (new) | Env precedence/validation/secrets, settings isolation, proxy opt-in, WSGI/ASGI startup, env creation |
| `tests/test_api_foundation.py` (new) | PG/migrations/cache, probes, errors, versioning, pagination, CORS, redaction and 68 existing route/method entries |
| `docs/DEVELOPMENT.md` (new) | Detailed configuration, PostgreSQL, initialization, security and deployment-limit runbook |
| `docs/MILESTONE_1_REPORT.md` (new) | This assessment, evidence, changed-file inventory and stop condition |

The nine original Milestone 0 documents remain byte-for-byte unchanged, as do all files in `apps/`, the seven original test modules, Compose, Dockerfile, dependency declarations and lockfiles. No dependency was added; the new helpers use the standard library and existing Django/DRF.

## Final foundation architecture

- Existing `nocta/` project plus accounts/catalog/audio/social/moderation remains. Config/observability/probes are project-level infrastructure, not empty new apps or new microservices. Business logic in existing domain services is untouched.
- Base/dev/test/prod settings are retained. Development alone reads .env. Exported variables win; test/prod require injected connection config. Production cannot enable DEBUG by an environment toggle and rejects weak/missing secrets, wildcard hosts, missing DB identity/password, invalid delivery/proxy and unsafe origins.
- PostgreSQL remains the only backend. Connect timeout default5s, connection age60s (test0), health checks on, explicit autocommit/request-transaction behavior and optional libpq TLS configuration. Production role provisioning and remote TLS deployment remain operator responsibilities. No indexes or constraints were changed.
- DRF retains `/api/v1/`, existing serializers/authentication/permissions/filters, pagination20/max100 and shared exception envelope. Only operational probes bypass authentication/throttle caches. Existing custom User remains configured as `accounts.User`; no destructive migration or auth workflow implementation was undertaken.

## Final verification

The canonical runner was executed successfully:

```bash
.venv/bin/python scripts/check_backend.py
```

It reads local connection variables safely, selects test settings, and executes these exact subprocess commands under the same interpreter:

```bash
python -m ruff check .
python -m ruff format --check .
python manage.py check --database default
python -m pytest --ds=nocta.settings.test -q
python manage.py makemigrations --check --dry-run
python manage.py spectacular --file <temporary-directory>/openapi.yaml --validate --fail-on-warn
```

Results: **99 passed, 0 failed, 0 skipped** (21.76 s), including all 47 original tests and 52 new cases. Ruff lint passed; 81 Python files passed format check. Django database checks had no issues. Migration drift: no changes. Strict OpenAPI: passed. A prior new-test command omitted injected DB credentials and produced five PostgreSQL setup errors; re-running with the required local connection variables passed all 52 new cases. No SQLite substitute, assertion weakening, mocks replacing real model/PG tests, or migration reset was used. Only dependency-outage/log-error tests simulate failures deliberately.

Additional exact entry-point commands executed:

```bash
UV_CACHE_DIR=/workspace/.cache/uv uv sync --frozen
.venv/bin/python scripts/init_env.py
.venv/bin/python scripts/bootstrap.py
.venv/bin/python manage.py runserver 127.0.0.1:8001 --noreload
# After securely injecting .env connection/secret values:
DJANGO_SETTINGS_MODULE=nocta.settings.production NOCTA_DELIVERY=nginx .venv/bin/python manage.py check --deploy --fail-level WARNING
DJANGO_SETTINGS_MODULE=nocta.settings.production NOCTA_DELIVERY=nginx NOCTA_TRUST_PROXY=1 .venv/bin/gunicorn nocta.wsgi:application --bind 127.0.0.1:8002 --workers 1 --log-level warning
```

Frozen sync checked 29 installed packages without lockfile changes. Env initialization preserved the existing file. Bootstrap found no unapplied migrations and preserved the existing cache table. Deployment checks reported **no issues or warnings**. Isolated subprocess tests also initialized WSGI and ASGI with production settings; an ASGI server/load test was not run.

Real HTTP checks using urllib/http.client verified 200 expected JSON and request IDs for `health/`, `health/live/`, `health/ready/` and paginated `tracks/` on the fresh dev server. The production-settings Gunicorn process returned 301 for plain HTTP and 200 with request IDs/HSTS when the explicitly trusted ingress scheme header was supplied. This is a loopback ingress simulation, not a public TLS/Nginx deployment test.

Fresh initialization proof: a temporary PostgreSQL database was created using the existing local role, bootstrap ran twice, and a marker User and cache entry inserted between runs were preserved. MigrationExecutor reported no pending migration plan. Only the newly created scratch database was dropped afterward. The existing development database was never reset. The new tests independently verify real PostgreSQL vendor/Read Committed/autocommit, migration graph, configured user relation and repeatable database cache initialization.

OpenAPI parity check generated `/tmp/nocta-m1-final.yaml` using the same strict command as baseline and compared parsed YAML: **all 63 baseline operations retained; every non-health operation definition and all pre-existing component schemas identical**. Only two paths were added: `/api/v1/health/live/` and `/api/v1/health/ready/`. The original health route retains its 200 payload and adds documented generic 503/no-auth/no-throttle operational semantics. All 68 existing documented method/path entries resolve to compatible Django views. Existing product regression tests passed without modification.

Documentation links, Git whitespace checks, sensitive-file ignore rules, branch base and unchanged protected-history/source paths were checked before commit. No generated secret, schema artifact, local media or environment file is included in the commit.

## Compatibility changes, limits and deferred work

Intentional foundation changes: development auto-loads .env; malformed typed config fails early; production requires explicit password-based DB config and HTTPS origins; production requests receive no-referrer; Django non-debug API errors outside DRF are generic JSON; probes are independent of user credentials/throttles; requests gain a correlation header. No product payload or product endpoint was redesigned.

No unresolved M1 implementation blocker remains. Production readiness is **not** claimed: real TLS/ingress/Nginx media integration, staff MFA/roles, backups/restore, restricted database roles, log aggregation, worker sandboxing, actual-byte reconciliation, cleanup scheduling, copyright/retention policy and provider access still require later milestones/operator work. Complete container image rebuild, remote DB TLS, ASGI serving/load and load/restore drills were not run. JSON logs intentionally omit stacktraces/messages, sacrificing diagnostic detail until scrubbed error reporting exists; third-party/stdout/ingress logging needs separate protections. Current readiness is minimal local DB/storage availability, not full subsystem certification.

Milestone 1 is complete for the verified development/testing foundation and ready for explicit Milestone 2 approval. Existing later product features remain as baseline functionality, without new authentication, uploads, audio processing/streaming, playlists or social implementation. **Stop here. Do not start Milestone 2 automatically.**
