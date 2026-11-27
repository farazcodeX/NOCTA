# Disaster recovery

Proposed objectives for the initial single-host service: RPO24hours with successful
nightly coordinated backups and RTO4hours after a declared incident. These are
planning targets, not achieved production guarantees. Actual volume, off-host
transfer, staffing and host rebuild time must be measured in scheduled drills.

1. Declare incident ownership and freeze ingress, web, audio, email and scheduled writers; prevent split
   brain with the old deployment. Preserve protected logs and current storage.
2. Select a completed off-host backup and matching release image/configuration.
   Obtain recipient private key through the approved separate recovery custodian.
   Verify encrypted artifact checksum/decryption and manifest/pg_restore listing.
3. Provision a fresh isolated PostgreSQL17 target owned by migration identity and an
   empty private media target. Restore with BACKUP_AND_RESTORE.md. Never overwrite
   an active system or assume DB-only recovery preserves media references.
4. Preserve restored audit/evidence. Run `python manage.py invalidate_restored_sessions --actor ADMIN --confirm` offline: all API token versions advance, AuthSessions
   are revoked, Django admin sessions and email challenges are invalidated, and
   cached step-up/throttle proofs clear. An append-only recovery audit remains.
   Users need new login; staff need fresh MFA. Keep the email worker stopped until
   invalidation commits. Restored pending verification/reset deliveries are then
   cancelled on claim. Do not edit attempt budgets or requeue uncertain handoffs.
5. Reapply restricted runtime/backup grants; run schema/config/runtime checks, media
   reconciliation in dry-run, waveform/playback/Range/enforcement checks and a
   complete representative workflow. Verify storage ownership/free space.
6. Existing queued jobs and immutable attempt keys restore with the DB. Stale worker
   leases recover through the existing expiry/fencing protocol; do not manually
   copy an old worker or rewrite active media pointers. Inspect failed jobs before
   retry. Stop all old writers before cutover.
7. Verify actual TLS/DNS/SMTP/monitoring/backup credentials and host policy on the
   replacement host. After invalidation and runtime grants are verified, start
   the matching web, audio and email services with ingress still frozen. Confirm
   private worker health and process only new smoke-test challenges. Cut over
   traffic only after the incident owner approves. Keep old artifacts
   protected until the adopted retention policy permits release.
8. Record real restoration duration/data gap, notify affected users under the adopted
   policy, and perform a follow-up review. Rotate compromised credentials rather
   than merely restoring their old values.

The local drill restores accounts/profile, track and playlist order, authentication
records under the invalidation policy, current media version and byte checksum,
waveform, evidence and audit. It does not prove production RPO/RTO, off-host transport,
public DNS recovery, SMTP delivery or legal incident-notification obligations.
