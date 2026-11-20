# NOCTA backend

Django/DRF modular monolith for a private music library and future music-sharing platform. Milestone 1 stabilized startup/configuration; Milestone 2 adds stateful JWT sessions and strengthens account/profile workflows; Milestone 3 adds the catalog/library publication and playlist-order foundation. Existing product features are retained. The React frontend lives in `frontend/`; see its README for the current implementation.

## Requirements and quick start

Python **3.12 or 3.13** (CI: 3.12), **uv 0.13.5**, **PostgreSQL 17**, and FFmpeg/FFprobe on PATH. Docker with Compose is the simplest local PostgreSQL setup. Dependencies are pinned by `uv.lock`; do not regenerate lockfiles for installation.

```bash
uv sync --frozen
uv run python scripts/init_env.py
# Creates a mode-0600 .env with random local credentials; reruns preserve it.
docker compose up -d --wait db
uv run python scripts/bootstrap.py
uv run python manage.py runserver 127.0.0.1:8000
```

Development settings automatically read the checkout's `.env`. Exported variables take precedence. Production and test settings do **not** automatically read that file. The bootstrap command runs Django/database checks, migrations, cache-table initialization and media-directory creation; it is safe to repeat. It does not reset data or start services. Existing product audio jobs require a separate `uv run python manage.py process_audio` process; this milestone does not change those workflows.

In the managed cloud environment, if the default uv cache is read-only, set `UV_CACHE_DIR=/workspace/.cache/uv` before using uv. Use the existing checkout; creating another worktree is unnecessary unless explicitly requested.

## Verification

With local PostgreSQL running:

```bash
uv run python scripts/check_backend.py
```

This reads local connection configuration without shell evaluation, explicitly selects `nocta.settings.test`, and runs Ruff lint/format, Django checks, the full PostgreSQL pytest suite, migration drift and strict OpenAPI validation. It exits nonzero at the first failed command. The test role needs permission to create a disposable test database; do not use production credentials. CI supplies its own isolated PostgreSQL configuration.

For manual commands, inject connection variables securely first and select test settings explicitly:

```bash
uv run pytest --ds=nocta.settings.test -q
DJANGO_SETTINGS_MODULE=nocta.settings.test uv run python manage.py makemigrations --check --dry-run
DJANGO_SETTINGS_MODULE=nocta.settings.test uv run python manage.py spectacular --file /tmp/nocta-openapi.yaml --validate --fail-on-warn
```

Bare `pytest` can inherit `DJANGO_SETTINGS_MODULE=nocta.settings.development` from your shell and run with development throttles/cache. `--ds` takes precedence. Keep the original tests intact; the M1 check run passed **99 tests**, comprising 47 existing tests and 52 new foundation cases.

## API and operational probes

The API remains `/api/v1/`. Generated OpenAPI: `/api/v1/schema/`. Admin: `/admin/` (session/CSRF protected). No public `/media/` route is configured.

| Endpoint | Meaning |
|---|---|
| `/api/v1/health/` | Existing database health contract, now returns generic 503 on database failure |
| `/api/v1/health/live/` | Process responsiveness without DB, auth or throttle-cache access |
| `/api/v1/health/ready/` | Database connectivity plus readable/writable/executable private media directory |

Successful probes return `{"service":"NOCTA","status":"ok"}`; failures return `{"service":"NOCTA","status":"unavailable"}` and 503. Probes are unauthenticated, unthrottled and `no-store`, expose no topology/configuration, and never provision storage. Readiness is a minimal check, not proof of completed migrations, cache availability, worker progress or full storage health.

API errors retain `{error:{code,message,details}}`; in non-debug mode, routing failures and unhandled API errors also receive generic JSON. Responses include a generated `X-Request-ID`. Structured logs contain request ID, method, status and elapsed time, never request bodies, URLs, tokens or raw exception text. See the runbook for logging limitations.

## Configuration and project map

[`.env.example`](.env.example) lists settings and safe defaults. [Development and operations](docs/DEVELOPMENT.md) describes production requirements, database roles/TLS, initialization, logging and recovery boundaries. [Milestone 1 report](docs/MILESTONE_1_REPORT.md) records the assessment, changed files and actual verification.

```text
nocta/                settings, configuration helpers, API conventions, operational probes,
                      safe logging, URLs, WSGI and ASGI entry points
apps/accounts/        existing UUID User, profiles, authentication and quota authority
apps/catalog/         existing track/playlist metadata, policies and discovery
apps/audio/           existing media lifecycle, worker and cleanup commands
apps/social/          existing interactions and feed
apps/moderation/      existing reports and audited actions
scripts/              private env initialization, repeatable bootstrap and backend checks
                      (existing HTTP smoke script retained)
tests/                PostgreSQL/product regression and foundation tests
docs/                 unchanged Milestone 0 blueprint plus M1 runbook/report
```

The existing `accounts.User` and migration history are preserved. No dependencies, database schema or product workflows were added by M1. See [Milestone 0 requirements](docs/PRODUCT_REQUIREMENTS.md) for the nine-document architecture blueprint and its explicitly proposed future features. Milestone 2 requires separate approval.

## Milestone 2 accounts

[Authentication architecture](docs/AUTHENTICATION.md), [account/profile API](docs/ACCOUNT_AND_PROFILE_API.md) and [M2 verification report](docs/MILESTONE_2_REPORT.md) describe the implemented account system. M2 adds one session-table migration; bootstrap applies it without replacing User or historical migrations. Pre-M2 JWTs require re-login during rollout. Current-session logout is explicit; legacy logout remains account-wide. Public email changes, staff MFA and full production deployment are outside this milestone. Milestone 3 requires separate approval.

## Milestone 3 catalog

[Tracks and library](docs/TRACKS_AND_LIBRARY.md), [playlists](docs/PLAYLISTS.md) and the [M3 report](docs/MILESTONE_3_REPORT.md) document the implemented catalog. Bootstrap applies the additive catalog migration. Publishing now requires existing ready media metadata; metadata creation never fabricates a playable track. Own-library/profile lists and revision-protected add/remove/move operations are available. Existing normalized artists/editors are retained; no new audio pipeline or later product feature is introduced. Milestone 4 requires separate approval.

Milestone 4: [audio upload API](docs/AUDIO_UPLOADS.md), [worker operation](docs/AUDIO_PROCESSING.md), [authorized streaming](docs/AUDIO_STREAMING.md), and [implementation report](docs/MILESTONE_4_REPORT.md).

Milestone 5: [search API](docs/SEARCH_API.md), [discovery](docs/DISCOVERY.md), [qualified playback events](docs/PLAYBACK_EVENTS.md), [handoff report](docs/MILESTONE_5_REPORT.md).

Milestone 6: [social architecture](docs/SOCIAL_ARCHITECTURE.md), [notifications](docs/NOTIFICATIONS.md), [activity feed](docs/ACTIVITY_FEED.md), [handoff report](docs/MILESTONE_6_REPORT.md).

## Milestone 7 moderation and staff security

[Architecture](docs/MODERATION_ARCHITECTURE.md), [API](docs/MODERATION_API.md), [staff MFA](docs/STAFF_SECURITY.md), [security assessment](docs/SECURITY_ASSESSMENT.md) and [handoff](docs/MILESTONE_7_REPORT.md). After migrations run `uv run python manage.py setup_moderation_roles`; assign roles only to independently verified staff. Run `uv run python manage.py expire_enforcement` regularly for expiry audit events.

## Final backend handoff (Milestone 8)

[Final architecture](docs/FINAL_SYSTEM_ARCHITECTURE.md), [deployment](docs/PRODUCTION_DEPLOYMENT.md),
[database roles](docs/DATABASE_OPERATIONS.md), [encrypted recovery](docs/BACKUP_AND_RESTORE.md),
[staff onboarding](docs/STAFF_ONBOARDING.md), [release gates](docs/PRODUCTION_RELEASE_CHECKLIST.md),
[API inventory](docs/FINAL_API_REFERENCE.md), [OpenAPI JSON](docs/openapi.json),
[React integration guide](docs/REACT_INTEGRATION_GUIDE.md) and [final report](docs/FINAL_MILESTONE_8_REPORT.md).
The React frontend lives in `frontend/`; see its README for the current implementation. Public production launch remains subject to the explicit infrastructure/legal gates.

`uv run python scripts/check_backend.py` runs all native checks plus generated API drift checks.
Regenerate the contract with `uv run python scripts/export_openapi.py` then
`uv run python scripts/export_api_reference.py`. Control-plane recovery/TLS tools also require
OpenSSL and Docker/PostgreSQL17 clients as documented; the CI image supplies GNU time for bounded measurements.

## Frontend M5 playback

The React frontend includes a shared audio player and queue against the existing
authorized streaming API. See [frontend setup](frontend/README.md) and the
[M5 report](frontend/docs/M5_REPORT.md). No backend application changes are required.

## Frontend Safety Center

Open Safety Center from Account to inspect your own reports, restrictions and
appeals. Report actions are available on supported content. Suspended active
accounts can use the restricted review option at sign-in.
[Frontend implementation report](frontend/docs/M10_REPORT.md)

## M13.5 rights provenance

Creator uploads can carry an accepted rights declaration. New audio requires an
accepted declaration for publication, while migrated existing tracks retain
`legacy_unverified` provenance and ordinary playback. See [rights
provenance](docs/M13_5_RIGHTS_PROVENANCE.md) for the API, staff permissions and
migration procedure.
