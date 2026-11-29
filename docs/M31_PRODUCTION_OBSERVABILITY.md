# NOCTA production observability

Use `python manage.py operations_status --check` from the authorized control plane under the runtime settings. It prints an aggregate JSON snapshot and exits nonzero if a condition needs attention. The command has no public HTTP equivalent. An absent snapshot or the generic `dependencies_unavailable` response means the command could not complete. Use readiness and private dependency checks to identify the failing component.

## Health and request telemetry

- `GET /api/v1/health/live/` checks that HTTP can respond. `GET /api/v1/health/` checks the database. `GET /api/v1/health/ready/` checks the database and local media directory access. All expose a minimal status response. Readiness performs no test write and cannot prove media integrity or decoder security.
- Count structured `http_request` events by server-resolved operation and status for request volume and error rates. Aggregate `duration_ms` by operation for latency. Keep the generated request ID for correlation only. Keep request fields, query strings, credentials, and user data out of new telemetry labels.
- Use repeated readiness failures or changes in request errors and latency to investigate service degradation. Confirm a sampling interval, thresholds, and alert delivery with the operator before treating them as release policy.

## Audio worker and storage snapshot

| Signal | Interpretation |
| --- | --- |
| `jobs` | Retained rows by fixed state. Unrecognized values are counted as `unknown` without exposing raw values. |
| `queue_oldest_seconds` | Age of the oldest queued row, including future availability and rows without a version. |
| `due_versioned_jobs`, `due_versioned_retries` | Queued rows with a version and due availability. The retry subset has at least one recorded attempt. These are point-in-time counts before lock eligibility. Recovery of expired processing leases is reported separately. |
| `active_versionless_jobs` | Queued or processing rows without a version. The worker cannot claim these. Use the [versionless inventory](VERSIONLESS_JOB_INVENTORY.md) to investigate their relationship and age. |
| `processing_oldest_update_age_seconds`, `expired_leases`, `processing_without_lease` | Oldest update age while in processing, expired timestamp count, and missing timestamp count. The age tracks the row's last update. Compare lease status with process supervision before intervention. |
| `retried_jobs`, `failed_job_reasons` | Retained rows with more than one recorded attempt and terminal failure counts by fixed reason. Explicit user retry can reset attempt counts. These are gauges rather than event counters. Superseded work and invalid media can fail independently of an infrastructure outage. |
| `worker_heartbeat_age_seconds` | Age of the last recorded loop entry or null if missing. The current cache key expires after 120 seconds. A worker busy on a long job can have no fresh heartbeat. Use process supervision and queue and lease progress to assess availability. |
| `storage_available`, `storage_free_bytes`, `storage_free_percent` | Local media directory access and filesystem capacity in the command context. Unavailable storage leaves capacity values null and other status fields usable. |
| `media_cleanup_pending` | Existing deletion queue size, including entries protected by references. A backlog alone establishes neither a failed deletion nor an orphan. |

The existing `uploads` aggregate is a retained session count. Use HTTP status and operation aggregates for upload endpoint failures. Cancelled or expired sessions include user actions and scheduled expiry, so these states cannot serve as failure counts. Job state, lease, and retry gauges may fall when records are removed. The snapshot performs aggregate database queries, including a job-table aggregate. Measure polling cost on a representative dataset before choosing a production schedule.

## Triage

| Condition | Operator action |
| --- | --- |
| `queue_old` or `worker_stale` | Compare due versioned work with the old backlog, current worker process state, and actual lease changes. Use existing `NOCTA_ALERT_QUEUE_SECONDS` and `NOCTA_ALERT_WORKER_SECONDS` settings. |
| `lease_expired`, `processing_lease_missing`, or `versionless_jobs_active` | Check worker rollout state and use the private inventory or approved investigation. Preserve leases, cleanup records, quota, and media references. |
| `processing_failures` | Compare terminal failure categories using the existing `NOCTA_ALERT_FAILED_JOBS` setting. `media_worker_unavailable` records an exception in the worker loop without exception text or payload data. |
| `storage_unavailable` or `storage_low` | Verify mount, access rights, and capacity under the runtime identity. Existing `NOCTA_ALERT_FREE_BYTES` and `NOCTA_ALERT_FREE_PERCENT` apply when capacity is measurable. |
| `media_cleanup_failed` | One structured warning includes the count of failed queued deletions during that run. Failed entries remain queued. Diagnose media access and permissions before running cleanup again. |
| `backup_unverified` | Check the private backup status and the verified backup artifacts. Use the existing `NOCTA_ALERT_BACKUP_SECONDS` setting. |

Existing thresholds are configurable inputs. This milestone adds no production threshold or alert destination. Follow the [operations runbook](OPERATIONS_RUNBOOK.md) for recovery and escalate persistent or repeated conditions through the approved control plane.
