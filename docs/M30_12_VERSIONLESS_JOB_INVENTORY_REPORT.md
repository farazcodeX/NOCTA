# NOCTA M30.12 versionless job inventory report

**Status — PASS — READ-ONLY INVENTORY VERIFIED**

Verification used synthetic PostgreSQL fixtures. No production database or infrastructure was accessed. The prevalence and causes of versionless jobs in production remain unknown.

## Baseline and artifacts

| Item | Verified result |
| --- | --- |
| Repository | `https://github.com/farazcodeX/NOCTA` |
| Branch and checkout | `feat/m30-12-versionless-job-inventory` in `/workspace/NOCTA-m30-12.XHzimz/repo` |
| HEAD and tree | `0208c5baf7d69c75d2572db550a49ac5fa11aa92` and `cdf6f7c7c7a5f68c137dd2956bd9592d038bc364` |
| Verified ancestors | M30.5 `3c0f2464eeeb8c266917930215482a3f588e5bcd`, merged main `15c565e4eccf6891b6abba0fb1fa182f4afeecd2` and M25 `c034ef0965c64d000c36d3eb74c3e90464d957d1` |
| Original workspaces | M30.7, M30.11 and other inventoried checkouts matched their starting refs, worktree registrations, tracked diffs, index and untracked-file checksums. The M30.11 diagnostic patch remains byte-identical in its own checkout. Local PR #28 evidence was unchanged. |
| New files | `apps/audio/management/commands/audit_versionless_jobs.py`, `tests/test_versionless_job_inventory.py`, `docs/VERSIONLESS_JOB_INVENTORY.md` and this report. All are untracked in the new checkout. |

## Inventory and interpretation

```sh
python manage.py audit_versionless_jobs
python manage.py audit_versionless_jobs --format json --limit 50
python manage.py audit_versionless_jobs --format json --limit 0
```

The inventory reports total jobs, versionless totals and percentage, state and relationship counts, time buckets and risk summaries independently of the detail limit. Age, lease and availability calculations share one timezone-aware timestamp. Unknown states are counted in a redacted `unknown` bucket because the raw state is an unrestricted string. Details expose only the job, asset and track IDs and the fields necessary to explain the findings. Lease tokens, raw errors, owner identity and media locations are excluded. [Usage and all seven classifications](VERSIONLESS_JOB_INVENTORY.md)

The schema requires a version for claim eligibility, while permitting the job FK to be null. A versionless job may have an asset, which has a track. The job has no direct UploadSession field. A session linked to the asset's valid active version is context for that asset, and a same-track session is weaker context. Neither proves an association to this job. The command identifies multiple versions/sessions, cross-track links, inconsistent session links and a competing job on the asset's active version without selecting or reassigning a version. [Audio models](../apps/audio/models.py) · [Historical backfill](../apps/audio/migrations/0003_processingjob_available_at_alter_audioasset_codec_and_more.py)

The queued-risk flag reflects the current queue age and state counters, including future availability. The summary separates queued rows beyond the alert age from active eligibility. Existing expired-lease monitoring counts strictly past lease timestamps. Missing timestamps or tokens are a separate stale-lease review. A versionless processing row satisfies the existing state-only scratch sweep guard, even with an expired lease. The audit does not infer a file orphan, quota mismatch or a safe delete decision from those flags. Release and cleanup semantics were inspected through the existing worker and transaction paths and were left intact. [Worker](../apps/audio/services.py) · [Upload transitions](../apps/audio/uploads.py) · [Cleanup](../apps/audio/cleanup.py) · [Metrics](../nocta/operations/metrics.py)

## Read-only and regression evidence

The command starts a PostgreSQL `REPEATABLE READ, READ ONLY` transaction before reading inventory data. It fails closed on another backend, an existing transaction or disabled autocommit. It never calls media storage, worker claim or processing, quota repair, cleanup or email paths. The test harness confirmed transaction modes using PostgreSQL, restricted inventory SQL to its transaction-mode statement and unlocked SELECTs, and compared complete fixture snapshots before and after text and JSON runs. That comparison covered user quota, track, asset, version, job fields including leases and availability, sessions, and cleanup queue rows. Tests also install sentinels that fail if worker or storage initialization is invoked.

The principal fixture contains 12 jobs, nine versionless and three versioned. It covers due/future queued, expired/unexpired/missing processing leases, completed, failed, cancelled, unknown, asset-linked, active-version-session context, track-only session context, ambiguous versions and a competing versioned job. Another fixture tests a cross-track active-version mismatch. Exact time boundaries include equality at the due timestamp and unexpired equality at the lease deadline. No direct job-to-upload-session fixture is possible through the schema. The related fixtures preserve that distinction.

The worker consistency test captures the two actual querysets without claiming a job or acquiring locks. On synthetic data the candidate accepts the due and expired **versioned** controls and excludes all versionless rows. The fresh queryset excludes a versioned control after its state changes to cancelled. That state change belongs to test setup for the predicate check and was not made by the command.

The positive detail run uses one transaction-mode statement and three SELECTs, comprising total count, grouped versionless aggregates and one bounded detail query. With `--limit 0` it uses two SELECTs. Relationship predicates use indexed foreign-key paths and SQL existence checks inside those queries. There is no per-record round trip or storage access. Exact totals and grouped aggregates can still scan a substantial data set. No production plan or latency was measured.

| Local command | Exit | Result |
| --- | --- | --- |
| `/workspace/NOCTA/.venv/bin/python -m pytest -q -p no:cacheprovider tests/test_versionless_job_inventory.py` | 0 | 7 passed, zero failed or skipped, 6.90 s. |
| `/workspace/NOCTA/.venv/bin/python manage.py check` | 0 | No issues. |
| `/workspace/NOCTA/.venv/bin/python manage.py makemigrations --check --dry-run` | 0 | No model changes detected. |
| Ruff lint and Ruff format check for the two new Python files | 0 each | Passed. |
| `git diff --check` | 0 | Passed. |

The tests used a new loopback-only PostgreSQL 17.12 container from an existing cached image. Synthetic setup and teardown were confined to the disposable test database. The inventory did not modify records, leases, quotas, cleanup rows or media files. The container and its anonymous volume were removed. No older test suite, hosted CI, remote Git operation, commit, PR, merge, release or deployment occurred. [Exact command log](../../evidence/commands.log) · [Exit codes](../../evidence/results.log) · [Focused pytest output](../../evidence/final-focused.log) · [Workspace preservation](../../evidence/final-integrity.log)
