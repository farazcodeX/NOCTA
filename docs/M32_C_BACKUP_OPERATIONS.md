# M32 backup custody and recovery operations

1. Use the approved public recipient certificate with the existing OpenSSL CMS AES-256-GCM backup. Keep the matching private key under separate recovery custody. Record the expected certificate fingerprint with `openssl x509 -in "$recipient_cert" -noout -fingerprint -sha256` from a trusted source. Retain access to older keys for bundles still covered by policy. Protect plaintext staging and recovery files.
2. Freeze writers and run the [coordinated backup](M31_BACKUP_RESTORE_RUNBOOK.md). Require exit zero and the protected status fields `ok=true`, `writers_quiesced=true` and `writer_restart_ok=true`. Review paused external writers separately. Missing, failed or stale backup status is a local alert. It does not establish an off-host receipt.
3. Transfer only completed `backup.cms` and `integrity.json` through the approved private off-host mechanism. Exclude partial directories, plaintext and private keys. Record the backup ID, encrypted SHA-256, artifact size, recipient fingerprint and release digest in a trusted operator record. Use a unique destination. On receipt, compare `sha256sum -- "$received/backup.cms"` and size against the trusted source record, require both files and record completion only after validation. The bundle and accompanying checksum alone do not establish origin. Track transfer failures separately and retain the last verified copy.
4. Fetch a whole committed copy, validate its receipt/hash and inject the key only in protected recovery. Set `PGDATABASE` to the fresh empty target and confirm that the private media directory is separate and empty. Use the existing commands.

   ```sh
   python scripts/backup_restore.py verify --backup "$received" --postgres-container "$toolbox" --recipient-cert "$recipient_cert" --recipient-key "$recipient_key"
   python scripts/backup_restore.py restore --backup "$received" --media "$isolated_media" --postgres-container "$toolbox" --recipient-cert "$recipient_cert" --recipient-key "$recipient_key" --confirm-empty-database "$PGDATABASE"
   ```

5. Reapply restricted grants and verify schema compatibility, original/rendition checksums and expected counts/bytes, staging and cleanup references, and authenticated playback and waveform. Leave a failed target offline. Follow the [disaster recovery procedure](DISASTER_RECOVERY.md) for session invalidation and approved cutover.
6. Local rotation requires explicit `--retain-count N --confirm-retention` on the backup command. It selects matching timestamped directories in the private root with an intact latest artifact and retains at least two. The tool cannot recognize policy holds or confirm off-host delivery. Leave rotation disabled until the owner verifies candidates, holds, remote receipts and retained keys. Keep held material out of the rotation root. Off-host deletion requires separate approved controls.

## Owner decisions and representative evidence

Approve off-host location and transport identity, access controls, capacity, receipt monitoring, deletion/hold policy, backup frequency and maintenance window. Name backup, recovery, alert and key owners. Approve recipient custody and rotation, acceptable recovery-point loss and end-to-end recovery time. Existing planning proposals are unapproved.

Use masked or synthetic data representative of owner-supplied PostgreSQL row counts, indexes and dump size, and media count, bytes, size distribution and working space. Include original and active/superseded media, staging, queued/expired jobs, cleanup and protected references. Measure capture, transfer, retrieval, key handoff, decryption/restore, app validation and cutover separately. Do not extrapolate from M31's two-file fixture.
