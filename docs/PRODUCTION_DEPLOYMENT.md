# Production deployment

Use `deploy/compose.production.yaml`, not the development compose.yaml. This is a
single-host topology; no production hostname, certificate, SMTP provider or external
backup destination was supplied in this task. Controlled local tests do not certify
public production infrastructure.

1. Provision a maintained Linux host, Docker Compose, private durable media/static
   directories owned for container UID1000, a protected secret/config directory,
   storage monitoring and encrypted off-host backup storage. Verify real UID mapping
   on rootless hosts. Never make media world-readable to solve permissions.
2. Build `docker build --target production -t nocta:RELEASE .`; publish the reviewed
   artifact to the adopted registry and record its immutable image digest. The Python
   base is digest-pinned Debian13; Python dependencies use requirements.txt hashes.
   PostgreSQL/Nginx default images are pinned to actual inspected digests. Rebuild
   intentionally for distribution security updates; apt package resolution means a
   source rebuild is not a bit-for-bit substitute for a retained release image.
   Build the corresponding frontend with `(cd frontend && npm ci && npm run build)`.
   Use the default same-origin API configuration. Copy only the contents of
   `frontend/dist` into a versioned release directory readable by container UID1000,
   and set `NOCTA_FRONTEND_DIR` to that directory. Retain the matching frontend
   build for rollback. The ingress mounts this directory read-only.
3. Copy the deployment, runtime and email env templates outside Git into
   mode-0600 files. Put SMTP configuration only in the email env file. Provide real values securely. Create separate migration and runtime
   files with their respective role credentials; do not give runtime the DB owner.
   The initial PostgreSQL administrator password is a separate file secret, never an
   application environment binding. Provide real TLS certificate/key files readable
   by Nginx UID1000 without public permissions. Nginx listens only for HTTPS.
4. `docker compose --env-file /etc/nocta/deployment.env -f deploy/compose.production.yaml config --quiet`
   validates interpolation without printing secret values. Start `db` only. Use the
   database initialization/grant commands in DATABASE_OPERATIONS.md from the trusted
   control plane. Do not publish a DB port to make administration easier.
5. Run `docker compose --env-file /etc/nocta/deployment.env -f deploy/compose.production.yaml --profile release run --rm release` once. It runs checks/migrations/cache/static
   collection/role-group initialization with the migration identity. Reapply runtime
   grants after every release so new audit tables keep strict permissions.
6. Install the two M34 AppArmor profiles on the approved Linux host and run
   `python scripts/deployment_preflight.py --apparmor-only` before starting the
   worker. Require both profiles in enforce mode. The base production Compose
   file selects the worker profile. Follow the [M34 host procedure](M34_SECURITY_HARDENING_REPORT.md#host-installation-and-verification).
   After the release and grants succeed, apply the SMTP network prerequisites
   below before starting the matching application services.

   ```sh
   docker compose --env-file /etc/nocta/deployment.env -f deploy/compose.production.yaml --profile email up -d --wait web worker email-worker nginx
   ```
7. Run `python scripts/check_production.py --database` in the web container and
   `python scripts/deployment_preflight.py --worker WORKER_ID` from the control plane.
   The strict host preflight checks non-root/read-only/capabilities/seccomp, effective
   cgroup bounds, exact AppArmor enforcement and guarded decoder execution. Verify the real public TLS chain/hostname,
   DNS, SMTP delivery, CORS/proxy behavior, backup restore and external monitoring.
8. Complete STAFF_ONBOARDING.md and PRODUCTION_RELEASE_CHECKLIST.md before admitting
   public users. No command in this repository automatically publishes or launches a
   real production environment.

The web/worker roots are read-only, capabilities dropped, no-new-privileges enabled,
and temporary storage bounded. API/worker media is writable; Nginx media and static
are read-only. Explicit memory/CPU limits are initial safety budgets, not measured
capacity promises. Decoder address-space/CPU/file limits remain. The worker has no
external network; Django and Nginx see each other only through the edge network.

For version transitions, follow the [M31 release and rollback gates](M31_RELEASE_ENGINEERING.md).
Confirm the old audio worker generation has exited before starting the new one.

Updates: announce a write-maintenance window, stop web, audio, email and scheduled writers,
take a verified coordinated backup, retain the old release image/config, run additive
migrations once, reapply grants, run checks, then start matching web and worker versions.
Schema rollback is not assumed safe: inspect migration compatibility and recover a
separate DB/media target if necessary. Never run migrations concurrently from web
replicas. Keep the old database/media offline until cutover is verified.

## Loopback-only private staging drill

From the repository root, build both release artifacts and run the disposable
Compose drill:

```bash
(cd frontend && npm ci && npm run build)
docker build --target production -t nocta-staging:local .
CHROMIUM_EXECUTABLE_PATH=/usr/bin/chromium \
  python scripts/verify_deployment.py --image nocta-staging:local --ingress-only --browser
```

The drill needs Docker Compose, OpenSSL, FFmpeg and, for `--browser`, Chromium
and `certutil`. The browser trusts only the disposable local certificate through
its staging trust store. The drill publishes a loopback HTTPS port, runs the
checks, and tears down its fixture project. Set `NOCTA_STAGING_BROWSER_OUTPUT` to
a dedicated output directory outside the checkout to retain screenshots. Keep
the default loopback bind for private staging. The existing ingress is HTTPS
only and publishes no HTTP redirect listener.

The ingress-only drill starts PostgreSQL, the migration service, web and Nginx.
It covers private upload admission and queue creation against real storage.
The browser option also loads generated, prepared playback fixtures for HTTPS
range delivery, seeking, and playlist checks. These fixtures have no processing
jobs. For
operational staging with the worker, use the production host procedure above and
run the full topology drill without `--ingress-only`. That mode requires both
AppArmor profiles in enforce mode. Enable mail delivery only after completing
the SMTP preconditions below.

## SMTP network and supervision

Set `NOCTA_EMAIL_ENV_FILE` to the private file created from
`deploy/email.env.example`. Move any legacy SMTP settings out of the shared
runtime and migration files. The shared runtime file supplies the same database
identity and Django signing key to web and email. The dedicated file supplies
the trusted SMTP host, port, authentication, STARTTLS and sender. The worker
rejects missing settings, disabled TLS, unapplied email migration, or inadequate
or overprivileged database grants before it claims any delivery.

Provision the external Docker bridge named `nocta-smtp` only after installing a
host firewall policy for its bridge interface. Use this interface name on the
single host:

```sh
docker network create --driver bridge --opt com.docker.network.bridge.name=nocta-smtp nocta-smtp
```

Docker Compose does not enforce a destination allowlist. In the host's Docker
forwarding policy, default-deny traffic from this bridge and permit new outbound
TCP connections only to the configured provider's approved addresses and SMTP
port. Permit established return traffic and only the host DNS path needed for
the approved SMTP name. Cover IPv6 too, or leave IPv6 disabled on this network.
Keep the egress bridge dedicated to the email worker and verify the allow and
deny paths on the actual host before enabling the email profile. If that policy
is absent, leave the profile disabled. There is no automatic creation of the
external network and no change to audio's internal-only network or web's existing
networks. The worker publishes no port and has no access to media or static files
via mounts.

Compose supervises the process and checks a private heartbeat. On SIGTERM the
worker finishes its in-flight delivery cycle and stops taking work. Compose
allows four minutes before forcing shutdown. If a handoff cannot finish in that
window, the existing lease and uncertain-handoff rules still apply. Heartbeat
freshness is evidence of a recent successful loop through the queue, while due
work age and failure counters show whether mail is progressing.

Actual local topology test: `python scripts/verify_deployment.py --image nocta-m8-production --local-drill`. It uses disposable roles/database/volumes/secrets/certificates,
binds loopback, and removes only its unique project. It requires both M34 profiles even
with `--local-drill`. The isolated decoder smoke in `scripts/verify_decoder_runtime.py`
remains available separately for environments used for development tests.
