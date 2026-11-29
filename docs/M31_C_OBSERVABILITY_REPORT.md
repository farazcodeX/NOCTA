# M31-C observability report

**Status — PARTIAL**

The local milestone extends the existing private JSON snapshot and structured logs. Production alert routing, polling cost at production data volume, independent worker liveness, and end-to-end availability remain unverified.

The snapshot groups stored job state and failure reason into bounded keys, separates due versioned work and retries from the whole queued population, and presents missing leases, active versionless jobs, and processing update age. Storage errors return an independent private alert while leaving the database snapshot available. Cleanup emits a bounded queued deletion failure count with the affected entries retained for retry. The worker loop's existing failure message has a dedicated safe event. The public liveness/readiness payloads and endpoint authorization are preserved. M30 worker locks, retries, and read-only inventory behavior are unchanged.

The existing logs already support request volume, response status, and latency aggregation. The repository has no alert destination to verify locally. A background-worker heartbeat can expire during a long processing cycle. Operators must use process supervision, the queue, and lease signals together. The repository's existing thresholds remain configuration, with production policy and ownership still to be agreed. [Operator guide](M31_PRODUCTION_OBSERVABILITY.md)

## Focused verification

Both runs used Django test settings, disposable loopback PostgreSQL 17.12, and synthetic data. The tests exercised the queue conditions and redaction, actual storage probe error handling, backup status parsing, preserved public readiness, request-log redaction, and cleanup retention. The first process loaded the draft formatter before the numeric count validation landed. Its three guard cases detected the draft behavior. The follow-up ran only those cases and the valid cleanup event, using the final formatter. All 12 unique cases passed across the applicable runs.

| Check | Exit | Result |
| --- | --- | --- |
| Focused snapshot, formatter, readiness, and cleanup tests | 1 | 9 passed, 3 formatter failures, 0 skipped in 8.43 s. |
| Final formatter guard and valid cleanup event | 0 | 4 passed, 0 failed, 0 skipped in 5.48 s. |
| `/workspace/NOCTA/.venv/bin/python manage.py check` | 0 | No issues, 1.512 s. |
| `/workspace/NOCTA/.venv/bin/python manage.py makemigrations --check --dry-run` | 0 | No changes detected, 1.013 s. |

Both disposable PostgreSQL containers, their anonymous volumes, and temporary test storage were confirmed absent after their respective runs. Cleanup exit was 0 for both. Ruff lint, Ruff formatting, and `git diff --check` passed for the changed files. [Exact first command](../../evidence/C-commands.log) · [Exact follow-up command](../../evidence/C-final-commands.log) · [First results](../../evidence/C-focused.log) · [Follow-up results](../../evidence/C-final-focused.log) · [First cleanup](../../evidence/C-cleanup.log) · [Follow-up cleanup](../../evidence/C-final-cleanup.log)
