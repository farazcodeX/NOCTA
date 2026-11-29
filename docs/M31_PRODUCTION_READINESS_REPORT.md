# NOCTA M31 production readiness report

## A. Executive summary

**Overall status — PARTIAL.** M31 strengthens strict worker preflight, adds cooperative audio worker shutdown, records and verifies database and media backup metadata, and extends private operations telemetry. It supplies release and rollback gates for the current Compose deployment. Local verification does not authorize release.

Two existing gaps were confirmed. Strict preflight had omitted the PID limit, and the audio worker had no cooperative SIGTERM drain. Both have targeted corrections. The backup rehearsal also exposed a quiescence check that missed clients with role-redacted activity metadata. The backup tool now rejects that state. The Builder still failed to enforce all requested worker resource ceilings and has no attached AppArmor policy for the probe. The runtime gate remains blocked. No production data or infrastructure was used.

## B. Workstream status

| Workstream | Status | Implementation | Evidence | Remaining limitation |
| --- | --- | --- | --- | --- |
| M31-A Runtime enforcement | BLOCKED | Fail-closed CPU, memory and PID bound comparison in deployment preflight | Eight focused checks passed. Real decoder smoke succeeded in a disposable container. Strict gate failed. | Real worker/decoder membership, full namespace and profile evidence, and effective CPU/memory/PID controls require a suitable host. |
| M31-B Backup and restore | PASS | Versioned manifest with source PostgreSQL version, byte totals, file counts and existing SHA-256; recovery-only synthetic stored fixture | Encrypted portable DB and private media backup restored into separate targets, with checksums and application readback. | Representative production volume, off-host transport, key custody and approved policies remain open. |
| M31-C Observability | PARTIAL | Bounded private queue/lease/retry/failure and storage signals, allowlisted cleanup/worker events | Focused synthetic PostgreSQL and telemetry privacy checks passed. | Monitoring transport, thresholds, persistence and on-call delivery require operator validation. |
| M31-D Release engineering | PARTIAL | Cooperative SIGTERM, Compose stop grace and version-aware release/rollback gates | Signal-driven command tests, Compose rendering, Django check and migration drift check passed. | No adopted-host worker handoff, full rollout or rollback rehearsal. |

## C. Verification evidence

The exact suite scope and commands are recorded in the [runtime report](M31_A_WORKER_RUNTIME_REPORT.md), [recovery report](M31_B_BACKUP_RESTORE_REPORT.md), [observability report](M31_C_OBSERVABILITY_REPORT.md) and [release report](M31_D_RELEASE_ENGINEERING_REPORT.md). The commands below use the established local interpreter at `/workspace/NOCTA/.venv/bin/python`, shown as `$py`. Django test settings were used for ORM and pytest checks. Temporary database ports, role bindings and secrets were supplied only to the disposable processes.

| Command | Exit | Result |
| --- | --- | --- |
| `PYTHONDONTWRITEBYTECODE=1 $py -m pytest -q -p no:cacheprovider tests/test_deployment_preflight.py` | 0 | 8 passed, 0 failed, 0 skipped in 0.03 s. |
| `PYTHONDONTWRITEBYTECODE=1 $py scripts/verify_decoder_runtime.py` | 1 | Direct Bubblewrap namespace setup blocked. |
| `PYTHONDONTWRITEBYTECODE=1 $py scripts/deployment_preflight.py --worker "$synthetic_container"` | 1 | Decoder passed. Effective bounds and AppArmor failed. |
| `$py -m pytest -q -rA -p no:cacheprovider --basetemp /tmp/nocta-m31-c.N5IRSl/pytest tests/test_operational_observability.py tests/test_operations.py::test_operational_snapshot_is_private_aggregate_and_alerts_backup_missing tests/test_api_foundation.py::test_readiness_requires_database_and_private_media_directory tests/test_api_foundation.py::test_correlation_and_log_formatter_do_not_leak_request_data tests/test_security.py::test_delete_replaced_audio_queues_all_versions_and_preserves_other_owner` | 1 | PostgreSQL 17.12. 9 passed, 3 failed, 0 skipped in 8.43 s. The failed cases exercised a cleanup formatter guard that was then corrected. |
| `$py -m pytest -q -rA -p no:cacheprovider --basetemp /tmp/nocta-m31-c.s1ASD0/pytest tests/test_operational_observability.py::test_cleanup_log_formatter_omits_unvalidated_count tests/test_operational_observability.py::test_storage_cleanup_emits_only_aggregate_failures_and_keeps_retriable_rows` | 0 | PostgreSQL 17.12. 4 passed, 0 failed, 0 skipped in 5.48 s. Covers all three failed cases and the related success-path event. |
| `$py manage.py check` | 0 | No issues, 1.512 s wall time. |
| `$py manage.py makemigrations --check --dry-run` | 0 | No changes detected, 1.013 s wall time. |
| `DJANGO_SETTINGS_MODULE=nocta.settings.test PYTHONDONTWRITEBYTECODE=1 $py -m pytest -q -p no:cacheprovider tests/test_audio_worker_shutdown.py` | 0 | 3 passed, 0 failed, 0 skipped in 0.03 s. |
| `DJANGO_SETTINGS_MODULE=nocta.settings.test PYTHONDONTWRITEBYTECODE=1 $py scripts/validate_deployment_files.py` | 0 | Compose assertions passed, 0.474 s wall time. |
| `$py scripts/verify_recovery.py --postgres-container "$container" --stored-fixture` | 0 | Real encrypted PostgreSQL 17.12 and media round trip, including the live client rejection test. 10.609 s wall time. |
| `$py -m pytest -q -rs -p no:cacheprovider --basetemp ../evidence/b-pytest-tmp tests/test_backup_integrity.py tests/test_operations.py::test_backup_rejects_symlinks_and_unconfirmed_quiescence tests/test_operations.py::test_backup_retention_requires_approval_and_preserves_unrelated_files` | 0 | 16 passed, 0 failed, 0 skipped in 6.43 s. An earlier run had 14 passes and 2 setup errors because it lacked the disposable database binding. |
| `$py -m pytest -q -rs -p no:cacheprovider --basetemp ../evidence/b-guard-tmp tests/test_backup_integrity.py::test_direct_seed_refuses_unsafe_database_context tests/test_backup_integrity.py::test_rehearsal_refuses_a_nonloopback_database` | 0 | Final shared loopback guard, 6 passed, 0 failed, 0 skipped in 0.04 s. |

Direct decoder verification on Linux 6.18.57 x86-64 exited 1 because Bubblewrap could not set up the UID map on read-only procfs. The cached container's real decoder path passed with synthetic audio, but its first evidence wrapper exited 2 due to shell syntax after the pass. The independent strict preflight returned 1 with decoder success, AppArmor absent and invalid cgroup bounds. Rootless Docker used cgroup driver `none`. Visible CPU was `400000 100000` versus one requested CPU, visible memory was `34359738368` versus 768 MiB requested, and visible PID limit was `max` versus 64 requested. Unit tests of comparison logic do not establish runtime enforcement.

The recovery path used PostgreSQL 17.12, real encrypted backup/restore and application verification over synthetic data in distinct source and restore databases. Its explicit stored-media fixture isolated recovery from the blocked application decoder path. The unmodified full-worker mode stopped at the pre-backup seed stage when the upload remained non-ready. Restored application records and media matched. The final fixture contained 2 media files totaling 105,457 bytes, a 203,635-byte database dump and a 328,125-byte encrypted artifact. Backup took 0.5188 s and backup verification plus restore took 0.7963 s. These timings cover the synthetic recovery operations only, with provisioning and application readback outside the timed windows. The rehearsal rejected missing, corrupt and still-connected source cases.

The verification left no disposable M31 Docker container or volume, database, media directory or pytest fixture directory in place. Evidence logs were retained outside Git. Test and teardown exits were captured separately. No prior M30 test group or query-plan diagnostic was repeated. The reviewed M30.7 service, M30.11 diagnostic script and M30.12 inventory implementation are byte-identical to M30.16.

## D. Production readiness matrix

| Capability | Classification | Evidence or requirement |
| --- | --- | --- |
| Worker CPU enforcement | BLOCKED BY ENVIRONMENT | Requested CPU and visible quota differ. |
| Worker memory enforcement | BLOCKED BY ENVIRONMENT | Requested memory and visible maximum differ. |
| Worker PID enforcement | BLOCKED BY ENVIRONMENT | Visible `pids.max` is unlimited. |
| Bubblewrap isolation | BLOCKED BY ENVIRONMENT | Decoder function passed in an isolated container. Full live worker path and namespace evidence remain outstanding. |
| UID/GID namespace isolation | BLOCKED BY ENVIRONMENT | Direct UID mapping failed. Approved worker and decoder child mappings remain unverified. |
| Seccomp and AppArmor | BLOCKED BY ENVIRONMENT | Seccomp filtering observed, AppArmor missing. Attest the adopted profile and effective boundary. |
| Database backup | VERIFIED IN NON-PRODUCTION ENVIRONMENT | PostgreSQL 17.12 logical dump and verified archive inventory. |
| Media backup | VERIFIED IN NON-PRODUCTION ENVIRONMENT | Full private fixture snapshot and SHA-256 verification. |
| Database and media restore consistency | VERIFIED IN NON-PRODUCTION ENVIRONMENT | Quiesced fixture restored into separate targets and verified through the application. |
| Restore integrity | VERIFIED IN NON-PRODUCTION ENVIRONMENT | Matching bytes and relationships, and rejection of missing and corrupt artifacts. |
| Backup encryption | VERIFIED IN NON-PRODUCTION ENVIRONMENT | Local recipient-based encryption round trip. Production key custody and off-host copy policy require owner approval. |
| Observability coverage | VERIFIED LOCALLY | Aggregates, bounded labels, protected output and redaction covered with synthetic tests. |
| Alert delivery | REQUIRES OWNER APPROVAL | Route existing and new conditions to named responders, and validate thresholds and persistence. |
| Worker drain procedure | VERIFIED LOCALLY | SIGTERM command tests and Compose rendering. Full live-worker handoff remains unverified. |
| Migration compatibility | VERIFIED LOCALLY | No M31 schema delta. The adopted environment's pending migration plan still requires review. |
| Rollback readiness | NOT VERIFIED | Documented gates and successful synthetic DB/media recovery. No actual release rollback rehearsal. |

## E. Remaining release blockers

| Missing evidence or decision | Why it matters | Next action and impact |
| --- | --- | --- |
| Approved non-production runtime host with delegated CPU, memory and PID controllers, namespace support and required MAC profile | A decoder can consume more resources than configured and the full boundary remains unattested. | Run strict preflight and live synthetic job probes on an equivalent host. Blocks release. |
| Evidence that all old audio workers are gone before new processes start, both during release and rollback | Mixed lock order can reintroduce concurrency failure. | Rehearse the version-aware handoff with immutable images, recorded process exits and a complete synthetic upload/playback. Blocks release. |
| Approved backup recipient custody, off-host retention, schedule and representative restore | Fixture timings do not establish production recovery objectives. | Agree on objectives, verify encrypted transport and measure a representative restore. Blocks release. |
| Adopted ingress, database role/schema compatibility, monitoring and operator routing | Health, grants, migration locking, delivery and rollback depend on the target. | Verify the actual target configuration and alerts on a production-equivalent non-production host. Blocks release. |
| Versionless job prevalence and causes | Local fixtures cannot establish operational exposure. | Treat inventory prevalence as unknown. Use the approved read-only inventory only in a separate authorized investigation. Blocks claims about production inventory. |

## F. Git evidence

- Branch `feat/backend-m31-production-readiness`.
- Worktree `/workspace/NOCTA-m31.ar5kpL/repo`.
- Starting commit `53f3de22852774499370436816303994ca8bcbe3`, tree `4cc028f5c2b65069e60905b1c11a43963496ebb3`.
- One local milestone commit with subject `chore(ops): establish production readiness foundations`. The final commit and tree IDs, exact path list and final status are recorded in the post-commit receipt outside the tree. This avoids a self-referential commit hash in a tracked file. From this worktree, use `git show -s --format='%H %P %T %s' HEAD`, `git diff-tree --no-commit-id --name-status -r HEAD` and `git status --short` to reproduce the receipt.
- No remote or production operation, frontend change, hosted CI or changes to PR #28 or M13.5. The M30.16 HEAD and clean worktree were preserved. The committed M30 source branches, indexes and untracked reports were compared with their saved starting state.

The milestone contains these 23 paths.

```text
apps/audio/cleanup.py
apps/audio/management/commands/process_audio.py
deploy/compose.production.yaml
docs/M31_A_WORKER_RUNTIME_REPORT.md
docs/M31_BACKUP_RESTORE_RUNBOOK.md
docs/M31_B_BACKUP_RESTORE_REPORT.md
docs/M31_C_OBSERVABILITY_REPORT.md
docs/M31_D_RELEASE_ENGINEERING_REPORT.md
docs/M31_PRODUCTION_OBSERVABILITY.md
docs/M31_PRODUCTION_READINESS_REPORT.md
docs/M31_RELEASE_ENGINEERING.md
docs/M31_WORKER_RUNTIME_ENFORCEMENT.md
docs/PRODUCTION_DEPLOYMENT.md
nocta/observability.py
nocta/operations/backup.py
nocta/operations/metrics.py
scripts/deployment_preflight.py
scripts/validate_deployment_files.py
scripts/verify_recovery.py
tests/test_audio_worker_shutdown.py
tests/test_backup_integrity.py
tests/test_deployment_preflight.py
tests/test_operational_observability.py
```

## G. Final recommendation

**NOT READY FOR PRODUCTION**
