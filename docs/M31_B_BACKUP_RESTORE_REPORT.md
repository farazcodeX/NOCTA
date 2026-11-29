# M31-B backup and restore verification

**PASS for PostgreSQL and private media recovery with disposable, synthetic data.** The rehearsal restored a consistent encrypted recovery point and verified application access from a separate database and media location. Production scheduling, storage, key lifecycle, capacity and recovery time remain unverified.

## Findings and changes

- An ordinary role in PostgreSQL 17.12 can see another role's session row while its `backend_type` is NULL. The previous quiescence query excluded that row. The updated backup counts opaque database sessions conservatively. The rehearsal held a runtime-role connection open and confirmed the read-only backup role rejected the attempted backup before creating its output.
- A regular file passed to the media option previously produced an empty archive. A destination under the media source could include the backup's own working files. The tool now rejects both cases, along with missing or symlinked media roots, before connecting to the database.
- New encrypted bundles contain a version 2 inner manifest. It records the UTC creation time, source PostgreSQL version, database dump size and the number and total bytes of archived media files. Verification checks the recorded counts and bytes in addition to the existing component and outer hashes, archive validation and `pg_restore --list`. Format 1 verification remains supported.
- The rehearsal can use trusted, generated stored media, explicitly selected with `--stored-fixture`. The stock full-worker path remains available on a suitable host. The CLI guards reject non-loopback PostgreSQL before connecting and reject direct child-phase calls outside the test settings and the matching generated recovery database name.

## Disposable verification

A new loopback-only container from the cached `postgres:17-alpine` image reported PostgreSQL 17.12. The drill created independent source and destination databases, used separate migration, runtime and backup identities, and wrote source media and restored media to separate directories. It exercised real CMS encryption/decryption with a temporary recipient certificate; no external key service, database or storage endpoint was used.

```sh
# With disposable POSTGRES_* values and PGSSLMODE=disable injected
/workspace/NOCTA/.venv/bin/python scripts/verify_recovery.py --postgres-container "$container" --stored-fixture

# With nocta.settings.test and the disposable PostgreSQL binding
/workspace/NOCTA/.venv/bin/python -m pytest -q -rs -p no:cacheprovider --basetemp ../evidence/b-pytest-tmp tests/test_backup_integrity.py tests/test_operations.py::test_backup_rejects_symlinks_and_unconfirmed_quiescence tests/test_operations.py::test_backup_retention_requires_approval_and_preserves_unrelated_files

# After making the final parent-host safety guard fail before connection
/workspace/NOCTA/.venv/bin/python -m pytest -q -rs -p no:cacheprovider --basetemp ../evidence/b-guard-tmp tests/test_backup_integrity.py::test_direct_seed_refuses_unsafe_database_context tests/test_backup_integrity.py::test_rehearsal_refuses_a_nonloopback_database
```

| Check | Exit | Results |
| --- | --- | --- |
| Stock full-worker rehearsal before changes | 1 | The synthetic upload returned HTTP 202. After the real worker call, the asset was still non-ready, so backup creation was never reached. Worker isolation remains a separate gate. |
| Stored-media recovery after the live-client quiescence fix | 0 | Whole command took 10.609 s. Verified separate database and media destinations, original/rendition hashes and bytes, track/version and playlist relationships, waveform and authenticated streaming, moderation evidence and audit records, session invalidation, runtime privilege restrictions, and rejection of missing and corrupt artifacts. |
| Focused backup tests against disposable PostgreSQL | 0 | 16 passed, zero failed or skipped, in 6.43 s. An earlier run without the disposable connection produced two database setup errors on the existing operations tests and 14 passes. |
| Final child and parent CLI guards | 0 | Six passed, zero failed or skipped, in 0.04 s. Four repeat the child guard coverage following the shared loopback change and two cover the parent guard. |
| Ruff format and lint for three Python paths | 0 each | Three paths already formatted, no lint findings. |
| Disposable resource cleanup | 0 | PostgreSQL readback showed zero rehearsal databases and roles. The specific container, its volume, the source/restored media, temporary keys/archives, and pytest temporary paths were independently checked for removal. |

| Recovery measurement | Observed |
| --- | ---: |
| Backup creation, inner integrity verification and encryption | 0.5188 s |
| Decryption, verification and restore into fresh database and media directories | 0.7963 s |
| Database dump | 203,635 bytes |
| Source media | 2 files, 105,457 bytes |
| Encrypted bundle | 328,125 bytes |

The timing excludes provisioning, role grant reapplication, application verification and off-host transport. No capacity, representative production data volume, production key custody, real-time archive transport, or approved RPO/RTO was established. The operator procedure and policy decisions are in the [backup and restore runbook](M31_BACKUP_RESTORE_RUNBOOK.md).
