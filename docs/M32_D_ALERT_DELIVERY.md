# M32 private alert delivery acceptance

Supported inputs are the control-plane `python manage.py operations_status --check` JSON and exit code, protected structured logs, minimal `/api/v1/health/live/`, `/api/v1/health/` and `/api/v1/health/ready/` responses, backup status and separately run strict worker preflight. The repository has no general alert transport. The email worker sends account email.

Run the command in the approved web runtime, for example `"${dc[@]}" exec -T web python manage.py operations_status --check` with the deployment Compose array. Require restricted DB grants, including aggregate reads and shared database cache access. Keep migration/admin credentials out of the collector. Provision private access to the protected backup status file and set `NOCTA_BACKUP_STATUS_FILE`. The supplied Compose manifest has no dedicated status-file mount. Verify actual runtime UID access, ingress TLS and approved private collector connectivity. The snapshot has no HTTP route.

| Signal | Evaluation |
| --- | --- |
| `worker_stale` | Nonempty queue plus missing or old heartbeat. The entry expires after 120 s. Corroborate with supervision, due work and lease progress. |
| `queue_old` | Uses `NOCTA_ALERT_QUEUE_SECONDS` and includes future and versionless rows. Compare with due versioned backlog. |
| `processing_failures` | Retained failed-row count, using `NOCTA_ALERT_FAILED_JOBS`. Identify sustained conditions using bounded reason counts. |
| `lease_expired` | Require operator-approved persistence and inspect process state and fencing before intervention. |
| `storage_unavailable` | Runtime storage probe failed. Correlate with readiness and separate capacity conditions. |
| `backup_unverified` | Missing, invalid, failed or stale local backup status. Review `NOCTA_ALERT_BACKUP_SECONDS` and separate off-host receipt. |
| Readiness failure | Use minimal readiness and database-only health. A command-level `dependencies_unavailable` result may come from a dependency other than the DB. |
| Runtime enforcement failure | Treat strict preflight nonzero as a release veto. Forward only the gate outcome and fixed condition code, with detailed host evidence kept private. |

## Configure and verify a receiver

Use one owner-approved non-production pair with private authentication, restricted egress and receipt logging. Configure timeout, polling interval and private persistence keyed by service/environment and fixed condition code. Parse exit 1 with valid JSON as an evaluated condition. Missing, malformed or timed-out output is a probe failure and must not clear an active alert. The status command does no deduplication or recovery notification. Forward only approved service/environment, fixed condition code, event state and timestamp. Omit raw status, unknown labels, account details, paths, request data and secrets. Approve thresholds, persistence, resend policy and responders before activation.

In a disposable DB and media context, point `NOCTA_BACKUP_STATUS_FILE` to a private missing fixture. Demand local `backup_unverified` and an actual isolated receiver receipt. Repeat polls and verify suppression. Replace the fixture using the existing backup status writer with an `ok=true`, `operation=backup` record. Confirm local clearing and recovery receipt if supported. Interrupt a disposable dependency to test probe failure. Record observation and receipt timestamps, latency, deduplication count and approved payload shape, then remove the resources. A command exit or log is local evidence only.

## Polling footprint

M32 measured 19 SELECTs per poll using the configured database cache and disposable PostgreSQL. At an illustrative 60-second interval, one poller would issue about 19 such SELECTs per minute. N pollers at T seconds would issue about `19 × N × 60 / T` per minute, excluding readiness, connection setup and preflight. Several statements aggregate retained history. Measure target-volume cost before approving poll frequency, concurrency, timeouts and threshold persistence. No poll schedule was enabled.
