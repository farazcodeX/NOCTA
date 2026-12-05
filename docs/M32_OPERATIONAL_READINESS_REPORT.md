# NOCTA M32 operational readiness report

## A. Executive summary

M32 verified the M31 source baseline and measured the actual private alert poll on disposable PostgreSQL 17.12. It defined acceptance procedures for runtime enforcement, worker handoff and rollback, backup custody and transport, and controlled alert delivery. No runtime, deployment, database schema, frontend or application code changed. The critical runtime and live handoff gates remain blocked.

## B. Workstream status

| Workstream | Status | Evidence | Remaining blocker |
| --- | --- | --- | --- |
| Runtime enforcement | BLOCKED | Builder capabilities unchanged. Existing strict gate preserved. [Runtime report](M32_A_RUNTIME_REPORT.md) | Approved equivalent host, delegated controllers, UID/GID maps and applied policies. |
| Worker handoff and rollback | BLOCKED | Documented two-generation rehearsal with delayed work, observed exit and rollback evidence. [Handoff report](M32_B_WORKER_HANDOFF_REPORT.md) | Suitable host and immutable old/corrected images, isolated DB/media, known schema and real worker smoke. |
| Backup operations | PARTIAL | Existing synthetic recovery retained. Defined trusted transport receipt and recovery ownership requirements. [Backup report](M32_C_BACKUP_OPERATIONS_REPORT.md) | Private off-host destination, key custody, approvals and representative restore. |
| Alert delivery | PARTIAL | 19 SELECTs per poll with the database cache and observed synthetic local alert. [Alert report](M32_D_ALERT_DELIVERY_REPORT.md) | Actual test receiver, persisted alert state, target polling cost, delivery and recovery receipts. |

## C. Verification evidence

- Baseline checked using `git branch --show-current`, `git show -s --format='%H %P %T'` and `git status --porcelain=v1 --untracked-files=all`. The M31 worktree was clean. Read-only environment discovery with `uname -sr`, `docker info --format '{{.CgroupVersion}} {{.CgroupDriver}} {{json .SecurityOptions}}'`, `findmnt -n -t cgroup2 -o TARGET,OPTIONS` and cgroup file reads found Linux 6.18.57, cgroup v2 driver `none`, read-only cgroup mount and an empty subtree-control file. Visible CPU, memory and task values were `400000 100000`, `34359738368` and `max`. Discovery exited zero. No strict worker probe was repeated.
- The new evidence harness `bash ../evidence/measure-poll.sh` created a fresh loopback-only PostgreSQL 17.12 container, applied `/workspace/NOCTA/.venv/bin/python manage.py migrate --noinput`, ran `/workspace/NOCTA/.venv/bin/python manage.py createcachetable nocta_cache`, then invoked `/workspace/NOCTA/.venv/bin/python - <../evidence/poll.py`. The actual Django `operations_status --check` returned status 1 and `backup_unverified` in two observations. The local cache used 17 SELECTs in 56.51 ms, and the database cache used 19 including two cache lookups in 24.12 ms. These are small synthetic observations, with no production load inference. Harness exit 0 and separate teardown exit 0. Container, volume and temporary directory confirmed absent.
- No pytest run or skipped cases. Prior M31 verification was not repeated. No restore, live handoff, actual receiver delivery or production-equivalent enforcement was executed. The final documentation diff and exact paths passed `git diff --cached --check`.

## D. Remaining owner decisions

- Supply an approved equivalent host, permission for harmless bounded probes, delegated cgroup v2 and required seccomp/AppArmor, and the process-observer access listed in the [runtime checklist](M32_A_RUNTIME_VERIFICATION.md).
- Supply two reviewed immutable releases, a synthetic account and fixtures, isolated Compose/DB/media, known schema compatibility and permissions to rehearse an ordered handoff and rollback. Mixed-version worker safety remains unverified.
- Decide backup cadence, quiescence and retention/holds, off-host destination and receipt, key custody and rotation, representative data size, backup and recovery owners, RPO and RTO.
- Supply an approved isolated receiver and authenticated transport, named responders, private scheduler/status mount, ingress and role configuration, thresholds, persistence/deduplication policy, escalation and recovery criteria. Approve target-sized query sampling before enabling polling.
- Any production versionless-job inventory requires separate authorization and an approved read-only path. Its prevalence and causes remain unknown.

## E. Production readiness matrix

| Capability | Evidence level |
| --- | --- |
| Worker CPU, memory and PID enforcement | BLOCKED BY ENVIRONMENT |
| Bubblewrap, UID/GID mappings, live process membership and sandbox scope | BLOCKED BY ENVIRONMENT |
| Effective seccomp and AppArmor for adopted worker | BLOCKED BY ENVIRONMENT |
| Database and media backup, encryption, restore consistency and integrity | VERIFIED IN NON-PRODUCTION ENVIRONMENT in M31 with synthetic fixtures |
| Off-host transfer, recipient custody, retention, scheduling and scale | REQUIRES OWNER APPROVAL and representative verification |
| Private snapshot query footprint and alert evaluation | VERIFIED LOCALLY |
| Delivery, persistence, deduplication, recovery, ingress and target DB roles | NOT VERIFIED |
| Worker drain behavior | VERIFIED LOCALLY in M31 with command tests, live handoff BLOCKED BY ENVIRONMENT |
| Migration compatibility | VERIFIED LOCALLY for absence of M31/M32 schema changes, prior release compatibility NOT VERIFIED |
| Rollback and complete post-handoff processing | NOT VERIFIED |

## F. Git evidence

- Branch `feat/backend-m32-operational-readiness` in `/workspace/NOCTA-m32.REqtI2/repo`.
- Starting commit `bca7f904928f15ab364c6499294bf76546312ab9`, parent `53f3de22852774499370436816303994ca8bcbe3`, tree `66dcb630fffd10f8666e7fbfc10822f5a72ff8f6`.
- Final commit, tree and clean status are recorded in the external post-commit receipt to avoid embedding a self-referential hash. No remote operations, production access, deployment or hosted CI occurred.
- Exact changed paths:

  - `docs/M32_A_RUNTIME_REPORT.md`
  - `docs/M32_A_RUNTIME_VERIFICATION.md`
  - `docs/M32_B_WORKER_HANDOFF.md`
  - `docs/M32_B_WORKER_HANDOFF_REPORT.md`
  - `docs/M32_C_BACKUP_OPERATIONS.md`
  - `docs/M32_C_BACKUP_OPERATIONS_REPORT.md`
  - `docs/M32_D_ALERT_DELIVERY.md`
  - `docs/M32_D_ALERT_DELIVERY_REPORT.md`
  - `docs/M32_OPERATIONAL_READINESS_REPORT.md`

## G. Final recommendation

**NOT READY FOR PRODUCTION**
