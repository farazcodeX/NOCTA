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

Ingress: NOCTA_TRUST_PROXY=true and NOCTA_NUM_PROXIES=1 only behind the supplied direct
Nginx ingress, which overwrites scheme and client IP headers. Direct backend access
must remain blocked. Additional proxies/CDNs need a separately verified trust-chain
configuration. Allowed origins are exact HTTPS origins; API cookies/credentialed CORS
are disabled. Browser idempotency and exposed Range/request-ID headers are explicit.
Nginx101MiB request cap matches the default100MiB audio limit plus multipart overhead;
change both deliberately if changing upload limits.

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
