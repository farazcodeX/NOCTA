# Operations runbook

Run private status checks and logs from the authorized control plane, never expose
SQL diagnostics or media storage paths through public health responses.

| Alert/incident | Response |
|---|---|
| DB unavailable | Check private service health/TLS/auth/storage/connection budget; stop write retries, preserve data, restore only into an isolated target if needed |
| Low media/disk capacity | Reject new uploads safely, inspect usage/reconciliation dry-run, add durable capacity; never erase evidence or ready media as an emergency shortcut |
| Account email backlog or failures | Run `operations_status --check` privately to distinguish stale heartbeat, old due work, expired leases, failed and uncertain deliveries. Follow [email recovery](EMAIL_DELIVERY.md#operator-workflow) |
| Old queue/worker stale | Check worker process, actual decoder preflight, current leases and host policy; restart only the worker you own, allow fencing/expiry, inspect bounded retries |
| Expired leases/stuck jobs | Confirm old consumer is stopped, inspect job/version state and existing recovery protocol; do not force active media pointers or bypass sandboxing |
| Repeated processing failure | Inspect safe failure codes/runtime version/quota/storage, reproduce only with synthetic fixtures; do not log user media/decoder output or disable validation |
| Backup failure/age | Keep old backups, inspect private status/destination/key/space and maintenance restart; retry after diagnosis, verify off-host transfer, run isolated restore drill |
| Moderation/copyright backlog | Assign trained authorized staff, escalate under policy, preserve reporter privacy/evidence; report counts are not automatic votes for deletion |
| Auth/stream denial spike | Correlate operation/status/request IDs, verify session revocation/policy/clock/keys; investigate abuse without logging tokens or weakening authorization |
| API5xx/latency/429 | Inspect aggregate logs, DB plans/locks/capacity, client retry behavior and shared rate budgets; do not blindly raise limits or add infrastructure |
| Audit/enforcement failure | Treat as a security incident, stop privileged mutations, preserve logs, check runtime grants/triggers and investigate with a separate administrator |
| Lost staff device | Separate-admin recovery ceremony; revoke sessions/device, re-enroll offline and verify; no password-only public reset |

Scheduling (operations-owned, not installed here): coordinated backup nightly in an
approved write-maintenance window; expiry audit command periodically; cleanup_media
and cleanup_discovery only after dry-run review; reconciliation periodically; private
status check every minute; regular off-host restore drills. Record owners and alert
contacts before launch. Existing commands respect retained media/evidence. Legal
release/erasure is not implemented as a scheduled deletion job.

Rollback: freeze writers, retain previous image/config and verified DB+media backup,
review migration compatibility, and use DISASTER_RECOVERY.md if schema rollback is
unsafe. Do not delete Docker volumes or reset a database to fix a password mismatch.
A whole-host outage also loses local media until backups are restored: no HA claim.
