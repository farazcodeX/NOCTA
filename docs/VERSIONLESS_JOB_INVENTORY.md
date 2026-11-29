# Versionless processing job inventory

Use this command to inspect audio processing jobs whose `version_id` is null. A missing version excludes a job from both stages of the current worker claim. The inventory describes that condition and its operational context. A row alone does not establish why the version is missing.

```sh
python manage.py audit_versionless_jobs
python manage.py audit_versionless_jobs --format json --limit 50
python manage.py audit_versionless_jobs --format json --limit 0
```

The default detail limit is 50 and the maximum is 1,000. Zero returns aggregates only. Details are ordered by creation time and job ID. `details_truncated` indicates that additional rows matched. Counts cover the full inventory at every limit. Unknown state strings are counted in an `unknown` bucket with the raw values redacted. Details use job, asset and track IDs and never include owner IDs, storage keys, URLs, raw errors or lease tokens.

The command reports asset and track relationships from their existing foreign keys. `session_context=asset_active_version` means the asset's active version belongs to that track and its linked session matches the track and owner. `track_only` means at least one session exists for the related track. `unavailable` means neither context was established. The schema has no direct job-to-session foreign key. These contexts cannot establish the job's original session or version. An active version may belong to a previous upload. Multiple versions or sessions, cross-track links, inconsistent session links and a separate job for the asset's active version all flag ambiguity.

| Classification | Meaning |
| --- | --- |
| `ACTIVE_QUEUE_RISK` | A queued row is counted in existing queue monitoring. This includes delayed jobs. The report separately identifies rows beyond the configured queue-age alert threshold. |
| `STALE_LEASE_REVIEW` | A processing row has an expired lease, a missing expiration timestamp or a missing lease token. Only past expiration timestamps count toward existing expired-lease monitoring. |
| `SCRATCH_RETENTION_REVIEW` | A processing row satisfies the current state-only guard that skips the age-based scratch sweep. |
| `HISTORICAL_RECORD_REVIEW` | A done, failed or cancelled row needs historical context. Failed rows may still count toward a failure alert. |
| `RELATIONSHIP_AMBIGUITY` | Associated records are multiple, contradictory or already linked to another job. |
| `UNKNOWN_REQUIRES_INVESTIGATION` | The state is unknown, creation time is future or unavailable, or a queued/processing job has no established track. |
| `NO_IMMEDIATE_OPERATIONAL_RISK` | A done or cancelled row has no immediate risk identified by the checks. Historical review still applies. |

Age, queue availability and leases use one timezone-aware clock. A due timestamp is at or before that time. An expired lease is strictly before it. `otherwise_due` means the job meets a state/time arm of the actual claim, while `claim_eligible` remains false because the version is null.

The command uses a PostgreSQL read-only, repeatable-read snapshot. It requires a fresh autocommit context and fails inside an existing transaction or on another backend. It makes no job, version, quota, lease, storage, scratch, worker, email or cleanup changes. Exact aggregate totals still require database work, so use an approved read account and agree on the timing with the production operator before any production run. Handle detail output as internal operational data. This command cannot establish production prevalence from test output or prove an orphaned file exists. A separate remediation proposal should independently verify the intended media version, provenance, current references, quota and retention constraints before requesting changes. The inventory does not repair or reassociate rows.
