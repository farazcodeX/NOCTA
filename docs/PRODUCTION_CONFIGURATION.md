# Production configuration

The exhaustive generated application variable inventory is CONFIGURATION_INVENTORY.md
(`python scripts/configuration_reference.py`). It lists code defaults without reading
secret values. deploy/runtime.env.example, deploy/email.env.example and deployment.env.example are templates;
blank required values intentionally prevent release. Never commit real environment
files, OTP provisioning files, DB dumps, recipient private keys or certificates' keys.

`DJANGO_SETTINGS_MODULE=nocta.settings.production` is explicit in every production
service, including release. Production rejects missing/weak Django secret, missing
DB configuration, wildcard hosts, non-HTTPS CORS/CSRF origins and non-Nginx delivery.
`check_production.py` adds release checks for independently provisioned JWT key,
trusted ingress, storage directories and restricted DB privileges.
Checks name failed settings, never print their values. Django settings may retain
compatibility defaults; passing imports alone is not the production release gate.

Secrets: DJANGO_SECRET_KEY (>=50 random characters), a separately generated
NOCTA_JWT_SIGNING_KEY (>=32), PostgreSQL passwords, SMTP credentials and OTP database
contents belong in the adopted secret manager/private files. Rotation revokes or
invalidates sessions as appropriate; plan JWT/Django key rotation rather than silently
reusing dev keys. Back up required secret-manager state separately from media/DB.

Database: explicit DB/user/password/host/port. External DB requires verify-full and
POSTGRES_SSLROOTCERT, with a verified server name/chain. Only the isolated single-host
Compose network may explicitly set NOCTA_DATABASE_LOCAL_NETWORK=true with SSLMODE=disable;
this is an acknowledged private-network deployment choice, not encrypted transport.
Runtime DB connection age defaults60s, connect timeout5s, test connections0s. Keep
web+worker+maintenance connections under the server budget. No arbitrary PostgreSQL
memory/connection tuning was introduced without measurements.

Ingress uses the supplied Nginx edge service and an unpublished web port.
Configure `NOCTA_TRUST_PROXY=true` and `NOCTA_TRUSTED_PROXIES` with the exact
Nginx socket-peer address on the web edge network. Prefer explicit individual
addresses. A CIDR can contain at most 16 addresses and must be dedicated to
trusted proxies. Confirm the peer remains stable on recreation or use an
operator-approved static assignment. A legacy `NOCTA_NUM_PROXIES` value grants
no trust. Do not copy fixture addresses into deployment configuration.
Additional hops must overwrite or safely append `X-Forwarded-For` and preserve
the same trust boundary. Revalidate actual HTTPS, host, CORS allow/deny and
CSRF behavior before release. Allowed origins remain exact HTTPS origins
and credentialed cross-origin API access stays disabled.
Nginx enforces 1 MiB for authentication bodies and keeps the existing 101 MiB
outer cap for media uploads. Django caps JSON, URL-encoded bodies and multipart
form metadata at 1 MiB. File parts still stream using the existing upload
limits and handlers. The unpublished local readiness path is HTTP-exempt.

Run the additive account-rate migration before starting updated web workers.
Reapply the documented runtime grants. The production database preflight checks
limiter-table access. Schedule `python manage.py prune_api_rate_buckets --limit
10000` periodically with the restricted runtime role. Observe whether a batch
reaches its limit and adjust scheduling to keep up with expiry. A rejected
account request returns 429 with Retry-After. A storage failure returns a
generic 503 for protected operations. See [M37](M37_API_PERIMETER_SECURITY_REPORT.md).

HSTS defaults0 with subdomains/preload false. Enable NOCTA_HSTS_SECONDS and optionally
subdomains/preload only after the real HTTPS/domain lifecycle is verified. Secure
admin/CSRF cookies and SSL redirect remain mandatory. Public TLS certificates are
external provisioning, not generated self-signed production credentials.

Media/worker: absolute durable MEDIA_ROOT, static directory, bounded upload size/
duration/quota/pending counts, TTLs, retry/backoff/retention settings and scoped
NOCTA_RATE_* variables remain in the inventory. User quota is a persisted per-account
field, not an invented global setting. Quota exhaustion is safe rejection, not a
reason to erase evidence or current playable audio.

Operations: NOCTA_BACKUP_STATUS_FILE points to the protected backup result JSON;
NOCTA_ALERT_* defines free-byte/percent, queue/worker age, failed-job, moderation and
backup-age thresholds. Snapshot/--check exits are not a configured alert provider.
Standard libpq PGHOST/PGPORT/PGDATABASE/PGUSER/PGPASSWORD/PGSSLMODE/PGSSLROOTCERT select
control-plane DB identity. NOCTA_MIGRATION_PASSWORD/NOCTA_RUNTIME_PASSWORD/
NOCTA_BACKUP_PASSWORD are operator-only provisioning bindings, not web settings.
Docker verification helpers use NOCTA_POSTGRES_CONTAINER and NOCTA_DOCKER_HOST_ROOT
only for disposable test topology. NOCTA_TIME_BINARY selects a trusted GNU time
binary for local benchmark tooling. None is a public API parameter.

The [email worker release checks](PRODUCTION_DEPLOYMENT.md#smtp-network-and-supervision) validate SMTP settings and runtime permissions separately from web.
