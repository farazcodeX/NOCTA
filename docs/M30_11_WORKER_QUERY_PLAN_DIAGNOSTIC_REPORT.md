# NOCTA M30.11 worker query-plan diagnostic

**Verdict — DIAGNOSTIC CORRECTED — NO INDEX CHANGE**

Updated `scripts/verify_search_plans.py` to explain both statements from the committed worker's `claim_job()`. The focused diagnostic passed on PostgreSQL 17.12 with 102 and 6,102 synthetic jobs. Each fixture had 60 eligible versioned jobs and zero eligible versionless jobs.

## Baseline and changes

| Item | Verified value |
| --- | --- |
| Repository | `https://github.com/farazcodeX/NOCTA` |
| Original branch | `fix/m30-7-upload-concurrency` |
| Diagnostic branch | `fix/m30-11-worker-query-diagnostics` |
| HEAD | `0208c5baf7d69c75d2572db550a49ac5fa11aa92` |
| HEAD parent | `3c0f2464eeeb8c266917930215482a3f588e5bcd` |
| HEAD tree | `cdf6f7c7c7a5f68c137dd2956bd9592d038bc364` |
| Initial state | Original branch had no tracked or staged changes and had the two existing M30.7 and M30.9 reports untracked. The new isolated checkout started clean. |
| Changed files | `scripts/verify_search_plans.py` and this untracked report. No test or worker source edits. |

The original branch, refs, index, worktree registration and report checksums matched their starting values. The new checkout has no configured remote. No commit was created.

## Derivation and safety

The script invokes the actual `claim_job()` function body with its two ORM `first()` calls intercepted for compilation. It freezes the claim clock for the sample, returns the fixture candidate ID to construct the exact second queryset, and stops before state or lease writes. A Django execution wrapper rejects all SQL during capture. After capture, the first queryset is evaluated as a read with row locking disabled. Its results must match the exact known eligible fixture IDs, and its first result must equal the UUID bound to the second statement.

The capture preserves and checks the candidate's inner media-version and track joins, job-creation ordering, version requirement, two eligibility arms and track-only lock. The second statement preserves and checks the job UUID, the same timestamp and state predicates, its ID ordering, no join and the job-only lock. Plans use `EXPLAIN (COSTS TRUE, VERBOSE TRUE, FORMAT TEXT)`. The two row-locking statements are only explained. Their locks and writes are never executed by this diagnostic. [Diagnostic implementation](../scripts/verify_search_plans.py) · [Committed worker](../apps/audio/services.py)

The obsolete `job_claim` probe selected only queued and due jobs from the job table and locked the job. It omitted expired leases, the version requirement, track selection and the fresh job read. Its output entry is gone. The focused `--worker-claim-only` mode emits the new `worker_claim` results without the general search/feed plans. Default invocations include `worker_claim` alongside existing non-worker plan output. The existing performance harness supplies the accepted `nocta_perf_*` database name and uses test settings. This run exercised focused mode. The broader harness was outside verification.

The script requires test settings, a loopback PostgreSQL endpoint, a disposable database named `nocta_plan_*` or `nocta_perf_*`, and empty account, track, version and job tables. It no longer loads the development `.env`. Synthetic rows roll back at the end of the probe.

## Fixtures and PostgreSQL observations

| Population | Mixed | Completed-heavy |
| --- | ---: | ---: |
| Due queued, versioned | 40 | 40 |
| Future queued, versioned | 20 | 20 |
| Expired processing lease, versioned | 20 | 20 |
| Unexpired processing lease, versioned | 20 | 20 |
| Versionless queued, due | 1 | 1 |
| Versionless processing, expired lease | 1 | 1 |
| Completed historical jobs | 0 | 6,000 |
| **Total jobs** | **102** | **6,102** |
| **Eligible versioned candidates** | **60** | **60** |
| **Eligible versionless candidates** | **0** | **0** |

The versionless controls were deliberately older than the selected due job. They were absent from the full candidate result set despite meeting the time and state predicates. Counts describe only the synthetic fixture. The script refreshes statistics for the job, version and track tables at each size. The result includes the server version, exact index definitions, bound parameters and all four plans. [Structured evidence](../../evidence/worker-claim.json)

| Dataset | Track candidate estimated plan | Fresh job estimated plan |
| --- | --- | --- |
| 102 jobs | Sequential scans on job, media version and track, hash joins, creation-time sort and `LockRows`. | Sequential scan with job UUID and eligibility filters, then `LockRows`. No join or sort. |
| 6,102 jobs | Two bitmap state index scans combined with `BitmapOr`, bitmap job heap scan with eligibility filters, hash join to a sequential version scan, primary-key track lookup, creation-time sort and `LockRows`. | Job primary-key index scan with residual eligibility filters, then `LockRows`. No join or sort. |

Relevant indexes include the job primary key, state and state pattern indexes, unique job-to-version and job-to-asset indexes, the media-version and track primary keys, and the media-version track and track/creation indexes. The job state indexes support filtering in the larger fixture. The schema has no job index covering the timestamp predicates and global creation ordering together. Plans estimate the choices a PostgreSQL planner made for these fixture sizes and distributions. They establish no production execution time, throughput, I/O, lock-wait or scale outcome. No index was added or recommended on this evidence.

## Generated SQL and parameters

The following statements came from the focused diagnostic's PostgreSQL compiler output. Whitespace is wrapped for readability. Parameter values are shown in their recorded UTC database representation.

### Track candidate

```sql
SELECT "audio_processingjob"."id", "audio_processingjob"."version_id", "audio_mediaversion"."id",
"audio_mediaversion"."track_id", "catalog_track"."id" FROM "audio_processingjob" INNER JOIN
"audio_mediaversion" ON ("audio_processingjob"."version_id" = "audio_mediaversion"."id") INNER JOIN
"catalog_track" ON ("audio_mediaversion"."track_id" = "catalog_track"."id") WHERE
((("audio_processingjob"."available_at" <= %s AND "audio_processingjob"."state" = %s) OR
("audio_processingjob"."lease_until" < %s AND "audio_processingjob"."state" = %s)) AND
"audio_processingjob"."version_id" IS NOT NULL) ORDER BY "audio_processingjob"."created_at" ASC
LIMIT 1 FOR NO KEY UPDATE OF "catalog_track" SKIP LOCKED
```

Parameters — `2026-11-29 10:01:52.459681+00:00`, `queued`, `2026-11-29 10:01:52.459681+00:00`, `processing`.

### Fresh job

```sql
SELECT "audio_processingjob"."id", "audio_processingjob"."created_at",
"audio_processingjob"."updated_at", "audio_processingjob"."asset_id",
"audio_processingjob"."version_id", "audio_processingjob"."available_at",
"audio_processingjob"."state", "audio_processingjob"."attempts",
"audio_processingjob"."lease_until", "audio_processingjob"."lease_token",
"audio_processingjob"."error" FROM "audio_processingjob" WHERE
((("audio_processingjob"."available_at" <= %s AND "audio_processingjob"."state" = %s) OR
("audio_processingjob"."lease_until" < %s AND "audio_processingjob"."state" = %s)) AND
"audio_processingjob"."version_id" IS NOT NULL AND "audio_processingjob"."id" = %s) ORDER BY
"audio_processingjob"."id" ASC LIMIT 1 FOR UPDATE SKIP LOCKED
```

Parameters — `2026-11-29 10:01:52.459681+00:00`, `queued`, `2026-11-29 10:01:52.459681+00:00`, `processing`, `44ad39a0-95fc-4cda-9819-58a67c31f747`.

## Local verification and cleanup

Used the existing cached `postgres:17-alpine` image, which reported PostgreSQL 17.12, in a new loopback-only container. Existing schema migrations ran only in that disposable database. The verification used the existing Python and Ruff installations. Test settings and disposable PostgreSQL parameters were set explicitly in a clean process environment.

| Command or verification | Exit | Result |
| --- | --- | --- |
| `/workspace/NOCTA/.venv/bin/python manage.py migrate --noinput` | 0 | Existing schema applied to the fresh disposable database. |
| `/workspace/NOCTA/.venv/bin/python scripts/verify_search_plans.py --worker-claim-only` | 0 | Both plans validated for both fixture sizes. |
| Same focused command with `POSTGRES_HOST=192.0.2.1 POSTGRES_DB=nocta_plan_guard` under a clean environment | 2 | Non-loopback configuration rejected before connecting. |
| PostgreSQL readback of account, track, media version and processing job counts | 0 | `0|0|0|0` after diagnostic rollback. |
| Ruff lint, Ruff format check and `git diff --check` | 0 each | Passed for the single changed Python file. |
| Stop and remove disposable PostgreSQL container and anonymous volume | 0 | Removed. |

[Focused exit codes](../../evidence/final-results.log) · [Rollback check](../../evidence/after-rollback.log) · [Loopback guard result](../../evidence/nonloopback.log)

No production data or media storage was accessed. No project test suite, hosted CI, remote Git operation, publication, merge or deployment ran.
