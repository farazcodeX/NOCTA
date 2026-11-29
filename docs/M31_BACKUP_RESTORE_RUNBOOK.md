# Coordinated recovery for PostgreSQL and private media

Use one completed backup directory as the recovery point for both PostgreSQL and the private media root. NOCTA uses PostgreSQL 17 in the supplied Compose topology and a private local filesystem for media. Static assets are regenerated from the matching release. The database holds track and artwork pointers, media versions and waveform data, upload/session and quota state, processing jobs and cleanup tasks. Preserve the entire private media tree, including original and current or superseded playback files, available staging files, artwork and work files. Keep the release image digest and non-secret configuration with the operational backup record.

## Capture a consistent point

1. Freeze ingress or other routes that can introduce writes. Suspend scheduled cleanup and reconciliation, other maintenance writers and manual sessions. Prevent an operator or automation from restarting them during the snapshot. Drain or stop existing workers per [the rollout runbook](M31_RELEASE_ENGINEERING.md).
2. Run the coordinated command during the approved window. It uses Compose to stop the running web, audio and email writers, checks their states, and resumes only services that were running at entry. The backup role also checks for other sessions on the source database before dumping. An opaque backend type is counted conservatively. Wait for unexpected sessions to clear and confirm the source remains frozen during the dump and media copy.
3. Treat the resulting directory as complete only when the tool reported success and the protected status record confirms writer quiescence and restart results. Resolve a failed writer restart separately. Verify the encrypted copy at its approved destination and protect the status record and logs as operations data.

```sh
python scripts/coordinated_backup.py --compose-env /etc/nocta/deployment.env --backup-env /etc/nocta/backup.env --media /srv/nocta/media --output /srv/nocta/backups --recipient-cert /etc/nocta/backup-recipient.pem --status-file /srv/nocta/backup-status.json --confirm-maintenance
```

Replace the example paths with provisioned control-plane paths. The media source must be a real directory, and the output must be outside it. Use the separate read-only PostgreSQL role from [Database operations](DATABASE_OPERATIONS.md). Keep configuration private and use protected credential injection. A successful backup records a UTC timestamp, source PostgreSQL version number, dump bytes, and archived media file/byte totals. Verification checks these totals against the selected payload, verifies hashes of the encrypted artifact and both inner components, inspects safe media members and lists the dump with `pg_restore --list`. The verifier also accepts legacy format 1 manifests. A backup process failure removes the partial artifact where possible.

OpenSSL CMS AES-256-GCM encrypts the bundle to the provisioned recipient certificate. Keep the private key under separate custody. Protect the temporary filesystem and unpublished plaintext intermediates with approved encryption at rest and sufficient capacity. The repository does not configure off-host retention, storage authorization, key custody or backup scheduling. [Existing backup implementation and prerequisites](BACKUP_AND_RESTORE.md)

## Restore and verify before cutover

1. Select one complete backup and the matching release image/configuration. Bootstrap a fresh isolated PostgreSQL 17 database owned by the migration role and an empty private media destination. Keep ingress and all writers stopped. Set `PGDATABASE` to the new database and use the protected migration-role binding.
2. Verify/decrypt on the recovery host and restore into the explicit empty targets. The commands check the payload before restore. PostgreSQL restores in one transaction, then the media tree is extracted. If either step fails, keep the target offline and rebuild fresh targets for the next attempt.

```sh
python scripts/backup_restore.py verify --backup /recovery/selected-backup --postgres-container TARGET_DB --recipient-cert /secure/recipient.pem --recipient-key /secure/recipient.key
python scripts/backup_restore.py restore --backup /recovery/selected-backup --media /srv/nocta/recovered-media --postgres-container TARGET_DB --recipient-cert /secure/recipient.pem --recipient-key /secure/recipient.key --confirm-empty-database nocta_recovered
```

3. Reapply role grants and invalidate old sessions through the established offline procedure. Confirm restored file counts and sizes, sample original/rendition hashes against trusted storage records, and verify track/version ownership and playlist, quota, evidence and audit relationships. Inspect queued and processing jobs, staging, cleanup and reconciliation through the existing read-only and dry-run tools. Preserve the original state until retention and evidence policy permit release. Verify fresh authentication, authorization, waveform and byte playback with the matching application before cutover. [Disaster recovery](DISASTER_RECOVERY.md) · [Audio lifecycle](AUDIO_ARCHITECTURE.md)

## Rehearsal and policy

`scripts/verify_recovery.py --postgres-container NAME` exercises the full existing flow on a disposable host that supports worker isolation. `--stored-fixture` rehearses database and media recovery independently of that gate. It creates trusted generated WAV/MP3 fixture data, exercises the upload and version activation relationships, and verifies authenticated restore from a fresh database and media root. Use only a disposable PostgreSQL container reachable over loopback. Keep the project's secure worker runtime checks as a separate release gate.

The existing proposals are a 24-hour RPO and a four-hour RTO, with seven daily completed backups and a separately approved off-host policy. Treat these as planning proposals pending owner approval. Measure repeatable capture and restore on representative volumes, including off-host retrieval, key access, host rebuild, verification and cutover. No new schedule or retention was enabled in M31.
