# Production release checklist

Repository completion is separate from public launch. Owners/prerequisites are explicit.

## A. Implemented and locally verified

- [x] Existing modular backend retained; real JWT/worker/cross-domain workflows.
- [x] Restricted runtime/migration/backup roles and tested audit DML/DDL denials.
- [x] Coordinated encrypted DB+media backup, integrity/corruption checks and isolated restore.
- [x] Recovery invalidates API/admin sessions/challenges and preserves audit/evidence.
- [x] Production image/Compose/private networks, release initialization and TLS Nginx config.
- [x] Local certificate/hostname/Range/ticket/enforcement/log-redaction verification.
- [x] Offline staff provisioning, TOTP verification/replay and independent recovery tests.
- [x] Private aggregate monitoring commands, configurable alerts and response runbooks.
- [x] Canonical strict OpenAPI/reference and React handoff; no frontend implemented.
- [x] Native/container regression, PostgreSQL upgrades/concurrency and bounded local plans/load.

## B. Requires actual deployment configuration

- [ ] Operations: real host/domain/DNS and trusted public TLS certificate/renewal.
- [ ] Operations/security: actual AppArmor/MAC and effective per-container cgroup limits;
      strict deployment_preflight must pass on the adopted production host.
- [ ] DBA: provision dedicated real credentials, external DB verified TLS if applicable,
      backups/connection budget/storage and restricted-role release check.
- [ ] Operations: immutable reviewed release images, approved signed-package/advisory review,
      secret manager, patching, persistent media capacity/encryption/ownership.
- [ ] Mail owner: SMTP account, sender DNS, TLS, dedicated bridge allow/deny checks and real verification/reset deliverability test.
- [ ] Backup owner: recipient/key custody, encrypted off-host destination, timer,
      retention approval, copy verification and production-sized restore drill.
- [ ] Operations: real monitoring/alert provider, protected log aggregation/retention,
      escalation contacts and observed service thresholds.
- [ ] Frontend/deployment owner: exact HTTPS CORS/CSRF origins and token handling;
      HSTS/subdomain/preload only after domain/TLS lifecycle confirmation.
- [ ] Repository owner: remote GitHub PR/Actions results; API access was Forbidden locally.

## C. Requires external approval or human operation

- [ ] Legal owner: copyright/complaint/privacy/counter-notice policy and secure contact process.
- [ ] Legal+operations: evidence retention/release/erasure and backup/audit implications.
- [ ] Security+operations: first-staff identity/enrollment and separate-admin recovery ceremony.
- [ ] Incident commander: named responders, access custody, rollback/cutover ownership,
      notification obligations and measured RPO/RTO approval.

Unchecked B/C entries are not completed merely by these documents. The backend and
controlled local checks can be complete while a public production launch remains gated.
