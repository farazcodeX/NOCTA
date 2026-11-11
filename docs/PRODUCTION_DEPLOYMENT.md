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
3. Copy deploy/deployment.env.example and runtime.env.example outside Git into
   mode0600 files. Provide real values securely. Create separate migration and runtime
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
6. On AppArmor hosts load the audited deploy/media-ci.apparmor profile and include
   `-f deploy/compose.apparmor.yaml` for the worker. Never select unconfined or grant
   SYS_ADMIN. Start web/worker/nginx only after the release step succeeds.
7. Run `python scripts/check_production.py --database` in the web container and
   `python scripts/deployment_preflight.py --worker WORKER_ID` from the control plane.
   The strict host preflight checks non-root/read-only/capabilities/seccomp, effective
   cgroup bounds and AppArmor plus actual decoder execution. A local-drill exception
   does not satisfy the production gate. Verify the real public TLS chain/hostname,
   DNS, SMTP delivery, CORS/proxy behavior, backup restore and external monitoring.
8. Complete STAFF_ONBOARDING.md and PRODUCTION_RELEASE_CHECKLIST.md before admitting
   public users. No command in this repository automatically publishes or launches a
   real production environment.

The web/worker roots are read-only, capabilities dropped, no-new-privileges enabled,
and temporary storage bounded. API/worker media is writable; Nginx media and static
are read-only. Explicit memory/CPU limits are initial safety budgets, not measured
capacity promises. Decoder address-space/CPU/file limits remain. The worker has no
external network; Django and Nginx see each other only through the edge network.

Updates: announce a write-maintenance window, stop web/worker and scheduled writers,
take a verified coordinated backup, retain the old release image/config, run additive
migrations once, reapply grants, run checks, then start matching web/worker versions.
Schema rollback is not assumed safe: inspect migration compatibility and recover a
separate DB/media target if necessary. Never run migrations concurrently from web
replicas. Keep the old database/media offline until cutover is verified.

Actual local topology test: `python scripts/verify_deployment.py --image nocta-m8-production --local-drill`. It uses disposable roles/database/volumes/secrets/certificates,
binds loopback, and removes only its unique project. Local TLS is not a public TLS audit.
