# M47 — Database completion and verification

M47 began from a clean `feat/m46-product-completion` checkout at
`8ed739de74990a27b9d894d4e10facb707f18c7f`. The work is on
`feat/m47-database-completion`. Verification used disposable loopback
PostgreSQL 17.12 and local Chromium.

## Schema review

The existing schema uses UUID entity keys, timezone-aware timestamps,
foreign keys and targeted unique and check constraints. The review covered
account and challenge lifecycle, artist profiles and credits, tracks,
media and quota, playlist membership and order, private listening history,
and moderation records. Playlist positions remain unique and nonnegative.
Artist credits remain independent of ownership. Account challenges retain
their purpose and lifecycle checks, and moderation evidence retains its
existing protective relationships. No schema changes were needed in those
areas for the failures observed here.

## Changes

| Area | Finding | Correction |
| --- | --- | --- |
| Media ownership | Individual foreign keys allowed an upload to reference a different owner's track, or an upload or active asset to reference a different track's version. | Three initially deferred composite foreign keys, backed by two concurrently built unique indexes. Installation and validation use separate migrations. |
| Upload retry | A failed upload with a missing job could move back to queued and return HTTP 202 without a job to claim. Inconsistent job or media version states also remained eligible for retry. | Require and lock a failed version and failed job, update the three records atomically, and clear the lease. Invalid state returns HTTP 409 and retains the original quota. |
| Upload status | Reading the job for each failed upload could add one query per row. | Join the reverse one-to-one job relation for status and paginated list reads. A regression test compares query counts with one and three failed uploads. |
| Username and email lookup | PostgreSQL evaluated Django's `UPPER(column::text)` lookup by walking the primary-key index and filtering. | Build two concurrent, nonunique expression indexes matching the lookups. Preserve the existing case-insensitive uniqueness constraints. |

The grouped implementation commits are `135ef72a5c4a745afadcc1edbba352876ad0d84e`
(schema), `1520a8c9693cc90819fbf7c5711657d1b3159912` (retry and focused tests),
and `1e806b103b8150b13c1328cc7d44d0c85ff59baa` (identity indexes). The
following verification commit records the regression test updates and this report.

[Database design](DATABASE_DESIGN.md#m47--media-relationship-integrity) ·
[Upgrade runbook](DATABASE_OPERATIONS.md#m47-upgrade)

## Verification

| Acceptance criterion | Status | Local evidence |
| --- | --- | --- |
| Fresh PostgreSQL bootstrap | VERIFIED | `python scripts/bootstrap.py` applied the full graph and provisioned the cache table and media directory. |
| Supported migration chain | VERIFIED | The M3-to-current media upgrade preserved the account, catalog and quota ledger. The M4 discovery upgrade preserved active version and playback session. A previous-audio-schema test showed that validation rejects incompatible data without rewriting it and preserves valid data. A seeded pre-index accounts schema successfully applied `accounts.0005`. |
| Migration drift | VERIFIED | `python manage.py check`, `python manage.py migrate --check` and `python manage.py makemigrations --check --dry-run` passed. `pg_constraint` and `pg_index` confirmed three validated, initially deferred FKs and four valid indexes. |
| Relationships and database constraints | VERIFIED | Committed invalid links raised the expected named PostgreSQL constraints. Existing nullable links, version deletion and unrelated owner records were tested. |
| Critical persistence and concurrency | TESTED | One of two simultaneous retry submissions returned 202, the other returned 409, and exactly one job remained. Account, upload cancellation and job claim concurrency also ran on PostgreSQL. |
| Upload, quota and deletion consistency | TESTED | Processed, failed, unprocessed and replacement deletion fixtures, cancellation and repeated cleanup, cross-owner preservation, and M46 upload rollback recovery passed. |
| Playlist order and stale writes | TESTED | PostgreSQL/API tests and two Chromium tests covered order and membership changes and the shared-editor stale poll case. |
| Relevant database queries | VERIFIED | Reviewed the high-traffic access paths and measured the identity lookups and repository plan diagnostics on synthetic data. |
| Worker-independent backend regression | TESTED | See command and result below. |
| Regression coverage for changes | TESTED | Added real PostgreSQL relationship, upgrade, retry, concurrency and list query-count assertions. Plan tests used the actual ORM identity lookups before and after the index migration. |
| Existing isolation boundaries | VERIFIED | Settings, frontend, decoder isolation policy and deployment files are outside the diff. Real decoder verification remains BLOCKED in this environment. |

The focused PostgreSQL group returned **40 passed**:

```sh
python -m pytest -q tests/test_media_relationship_migrations.py \
  tests/test_audio_migrations.py tests/test_versionless_job_inventory.py \
  tests/test_upload_retry_integrity.py tests/test_upload_concurrency.py \
  tests/test_security.py \
  'tests/test_audio_pipeline.py::test_idempotent_initiation_completion_and_single_job[database]' \
  tests/test_audio_pipeline.py::test_upload_finalization_rollback_keeps_retry_and_cleanup_consistent
```

The Chromium social integration suite returned **2 passed** for
`playlist-track-management.spec.js`. It ran the playlist membership and live
queue scenario and the shared-editor displayed-rows/polled-revision scenario
against a fresh test database. The Vite production build, `python
scripts/export_openapi.py --check`, `python scripts/export_api_reference.py
--check`, Ruff lint and Ruff formatting passed.

The first broad run reported **618 passed, 3 failed, 30 deselected**. Two
cleanup assertions expected only keys that were physically present. Under
M46, cleanup must also handle an original key that may have been promoted
before transaction rollback. The tests now verify the exact queue contents,
including that recovery key, along with storage deletion, quota release and
unrelated owner preservation. The third failure was in the real-decoder
portion of the upload idempotency test. Its database assertions passed.
The original worker assertion is retained as a separate `real_decoder`
case, outside the final worker-independent run. The database case verifies
repeated submission yields exactly one version and one queued job.

### Worker-independent backend command

```sh
worker_cases='formats_pipeline_and_seek or '\
'explicit_sessions_validate_real_formats or '\
'signature_or_decoder_rejects_invalid_media or '\
'corrupt_and_truncated_audio_are_never_ready or '\
'decoder_cannot_read_application_files_or_host_network or '\
'replacement_activation_and_failed_replacement_preserve_playback or '\
'transient_timeout_retries_keep_original or '\
'cleanup_protects_referenced_files or '\
'session_bound_tickets_revoke_immediately or '\
'waveform_resolution_is_configurable or '\
'superseded_failed_candidate_cannot_retry or '\
'decoder_runtime_limits_and_timeout or '\
'decoder_rejects_oversized_probe_response or '\
'resource_termination_retains_source or '\
'original_tampering_is_rejected_by_checksum or '\
'real_decoder'
python -m pytest -q -p no:cacheprovider tests \
  --ignore=tests/test_decoder_thread_budget.py \
  --ignore=tests/test_final_workflows.py \
  --ignore=tests/test_edge_cases.py \
  -k "not ($worker_cases)"
```

The final run returned **622 passed, 31 deselected**. Three test modules
requiring the decoder or its runtime were excluded at collection. No
worker host or production database was used.

## Query findings and remaining limits

Both identity probes used 25,000 synthetic accounts and the same ORM lookup
and order before and after the index change. Each old plan filtered 6,569
rows and recorded 6,593 execution shared-buffer hits. The new username and
email plans used the expression indexes with 3 and 4 hits respectively and
sorted one matching row. `python scripts/verify_search_plans.py` also
completed with 3,000 synthetic tracks and its separate two-stage PostgreSQL
job claim plan probe. The discovery, artist profile, playlist and private
media access paths retained their existing queries. Recently Played retains
its account/track uniqueness and recency index. These fixture measurements
do not represent production traffic or storage.

The inspected PostgreSQL session used Read Committed and UTC. The existing connection lifecycle
uses a configurable production connection age and connection timeout, with
short explicit transactions around multi-step operations. Physical media
cleanup and reservation reconciliation still cross the database/filesystem
boundary. Historical versionless jobs remain visible to the existing
inventory command. The optional legacy job-to-asset link remains governed
by the existing service and migration logic. Existing production records, migration duration under
production load and production decoder operation remain unverified. Run
the upgrade preflight on an approved target before validating real data.

The next milestone is **M48 — API Completion**, followed by M49 backend
finalization. M48 should verify the existing public contract and close
demonstrated API integration gaps.
