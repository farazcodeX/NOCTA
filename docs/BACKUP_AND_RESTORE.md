# Coordinated backup and restoration

A valid NOCTA recovery point includes PostgreSQL plus the entire private media
root: originals, staging/current/superseded renditions, artwork and any work files.
Waveforms/versions/quotas/relationships/evidence/audit/session state live in the DB.
Retain the exact release image and non-secret configuration; protect the secret
manager/DB encryption keys independently. There is no implemented object-storage
adapter or continuous WAL/PITR backup system.

Use `scripts/coordinated_backup.py` for the supplied topology. It records which
web, audio and email services are running, stops that set, and verifies
quiescence before calling the existing backup command. In its cleanup path it
starts only previously running services and checks the resulting states. The
private status file records before/after states and a separate restart result.
A stop error or transitioning writer blocks the snapshot. If restart fails,
inspect the recorded states and recover only the previously running services.
Quiesce scheduled maintenance and manual writers separately before the window.
Keep concurrent operators from starting writers during the snapshot.

```
python scripts/coordinated_backup.py --compose-env /etc/nocta/deployment.env --backup-env /etc/nocta/backup.env --media /srv/nocta/media --output /srv/nocta/backups --recipient-cert /etc/nocta/backup-recipient.pem --status-file /srv/nocta/backup-status.json --confirm-maintenance
```

The private backup env selects libpq backup identity inside the selected PostgreSQL
container. No password is put in argv. Compatible PostgreSQL17 pg_dump/pg_restore
come from that container, avoiding a mismatched host client. Native clients are
also supported if installed explicitly. Source paths and output must be on the
protected control plane. Media backups reject symlinks/nonordinary files.

The tool uses custom pg_dump --no-owner/--no-acl, a media tar, SHA256 manifest,
pg_restore --list and safe archive-member validation before finalizing. The payload
is encrypted with vetted OpenSSL CMS AES-256-GCM to the supplied recipient certificate.
The private decryption key need not exist on the backup host. Outer hashes detect
corruption; authenticated encryption protects payload integrity, not the provenance
of anyone holding the public recipient certificate. Protect origin/storage access
and adopt immutable/signed off-host storage according to operations policy.

Backup root0700, files0600, no symlink destinations. Incomplete payloads are removed
on failure; no completion message/status success is emitted. Controlled plaintext
drills require an explicit flag and are forbidden as a production substitute. Even
with encryption, temporary plaintext payloads require encrypted local storage and
capacity for dump+media+bundle. Do not use an untrusted shared TMPDIR.

Scheduling example: an operations-owned nightly timer runs the coordinated command
in an approved maintenance window, checks its exit and protected status file, copies
the completed encrypted artifact off host, verifies its checksum, and alerts on any
failure. No timer/off-host account/alert provider is configured by this repository.
Default retention deletes nothing. backup_restore.py --retain-count N
--confirm-retention enables explicitly approved count rotation (N>=2) only after a
verified latest backup exists; unrelated files and evidence holds are never pruned.
A proposed operational baseline is seven completed daily backups plus an approved
longer-term off-host policy; it is not a legal retention decision or active schedule.

To verify/decrypt offline:

```
python scripts/backup_restore.py verify --backup /recovery/selected-backup --postgres-container DB_TOOLBOX --recipient-cert /secure/recipient.pem --recipient-key /secure/recipient.key
python scripts/backup_restore.py restore --backup /recovery/selected-backup --media /srv/nocta/recovered-media --postgres-container TARGET_DB --recipient-cert /secure/recipient.pem --recipient-key /secure/recipient.key --confirm-empty-database nocta_recovered
```

Set PGDATABASE to the explicitly confirmed empty target and inject migration-role
credentials. The tool rejects a nonempty public schema/nonempty media destination,
validates before writing, restores DB in one transaction, then extracts only safe
files/directories. Keep target offline on any media failure and rebuild it from the
verified backup; a partial restore is not success. Never restore over an active DB.
Run invalidate_restored_sessions --actor ADMIN --confirm before reopening, then
reapply grants, bootstrap checks, compare media hashes/relationships/evidence/audit,
verify fresh login, waveform and actual playback, and complete DISASTER_RECOVERY.md.

`python scripts/verify_recovery.py` performs this complete encrypted isolated drill
with synthetic real-decoded audio, runtime-role application access, evidence/audit,
playlist order, session-policy invalidation and corruption rejection. It is evidence
of the procedure, not proof that a real off-host backup is configured or recoverable.
