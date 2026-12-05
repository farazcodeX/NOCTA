# M49 — Backend finalization and end-to-end verification

The clean starting checkout was `feat/m48-api-completion` at
`8313959a87f552e14eeae6a4aafaa9b8cc939e18`. M49 is on
`feat/m49-backend-finalization`. The final record is the commit adding this
file. To resolve its full SHA, run
`git log -1 --format=%H -- docs/M49_BACKEND_FINALIZATION.md`.

**Release decision remains blocked.** Local PostgreSQL, authenticated
STARTTLS, prepared-media HTTPS, and encrypted recovery provide backend
evidence. The remaining release gates require the approved hosting and
delivery environment.

## Implemented corrections

- `b63dcd2d63b5e5628d468fc33a8051606a9ab227` fixes two audio lifecycle
  defects. The worker persists the failure and quota transition before
  cleaning up its attempt output. If deletion fails, the existing
  storage-garbage queue retries it. A known-bad source test verifies a
  terminal rejection, cleared lease, released quota, and repeated cleanup
  after a filesystem error, without reaching media decoding. Retention
  now rechecks age, state, active references and evidence after locking
  the owner and track, so a version refreshed after the initial scan
  stays available with its reservation intact. Both new tests failed on
  the original behavior.
- `885b04100572500e719aab792901560eac4762c6` extends the existing ingress drill with
  direct HTTPS playback checks for prepared media. The recovery drill
  accepts a local Unix socket in its explicit stored-fixture/container
  mode, allowing both role and restore verification without publishing a
  PostgreSQL port.

## Workflow evidence

| Workflow | Status | What ran |
| --- | --- | --- |
| Account lifecycle | Verified locally | HTTPS registration and login in the staging browser. Real Django SMTP delivery of verification and reset in local tests, followed by HTTP confirmation and single-use rejection. API tests covered expiry, session revocation and account restrictions. |
| Track lifecycle | Tested | HTTPS draft creation, metadata editing, second-account denial, and draft deletion. PostgreSQL tests covered publication eligibility and takedown policy. The recovery drill published a track with prepared media. |
| Upload lifecycle | Verified through queue | Fresh WAV transfer over HTTPS persisted the matching source digest, version and job. Invalid signature returned 400. PostgreSQL tests covered completion rollback, retries, cancellation, stale claim fencing and expiry. |
| Real processing | Blocked | `python scripts/deployment_preflight.py --apparmor-only` returned `unavailable` for both `nocta-media-decoder` and `nocta-media-worker`. The cloud host lacked `/sys/kernel/security/apparmor`. Real decoder execution and activation of fresh uploads were not attempted. |
| Private playback | Verified with prepared media | Chromium played and sought at desktop and mobile widths through Nginx TLS. The direct HTTPS probe checked GET 200, exact 206 bytes, HEAD without a body, 416, If-Range fallback and ticket revocation. Browser/API tests also checked two-account denial, public byte ranges, direct internal URL denial, expired tickets and current media policy. |
| Playlists | Tested | HTTPS private playlist metadata, membership, reorder and removal persisted across sign-in. PostgreSQL tests covered collaborators, cross-account isolation and stale revision rejection. |
| Email | Verified on authenticated local STARTTLS | Verification and password reset messages reached the disposable receiver. SMTP 451 scheduled retry with the same Message-ID. An untrusted certificate stopped before handoff. Other tests checked outbox rollback, uncertain handoff, duplicate protection and log redaction. An approved external receiver and production SMTP were unavailable. |
| Storage and quota | Tested | Real PostgreSQL reservations, exact rollback and release, retained references, cleanup retry after simulated unlink failure and repeated maintenance. Live audio file decoding was outside these tests. |
| Operational configuration | Verified in disposable drill | Production Compose rendering, fresh migrations, private topology, runtime DB grants, database-backed cache, Nginx configuration, trusted loopback TLS, readiness, and private media boundary. Worker cgroup and AppArmor enforcement were outside this drill. |
| Backup and recovery | Verified with synthetic data | The encrypted drill restored PostgreSQL plus two stored media files totaling 105,457 bytes. It verified media checksums, restored-session revocation, runtime and backup-role privilege denials, refusal while a writer was connected, and rejection of missing or corrupted artifacts. The synthetic fixture did not measure decoding or establish off-host recovery. |

## Commands and results

The PostgreSQL 17.12 backend and recovery databases used disposable local
Unix sockets. The production-shaped ingress drill used a private Compose
database network and bound HTTPS only to loopback.

```sh
pytest -q -p no:cacheprovider tests/test_audio_pipeline.py::test_cleanup_rechecks_retention_after_version_changes \
  tests/test_audio_pipeline.py::test_worker_records_failure_when_rendition_cleanup_is_unavailable \
  tests/test_security.py tests/test_upload_concurrency.py tests/test_upload_retry_integrity.py

pytest -q -p no:cacheprovider tests/test_audio_pipeline.py::test_worker_records_failure_when_rendition_cleanup_is_unavailable \
  tests/test_audio_pipeline.py::test_original_tampering_is_rejected_by_checksum \
  tests/test_upload_concurrency.py tests/test_upload_retry_integrity.py

pytest -q -p no:cacheprovider tests/test_account_smtp.py tests/test_account_email_delivery.py \
  tests/test_email_release_integration.py tests/test_playback_renewal.py tests/test_m48_contract.py \
  tests/test_m31_contract.py tests/test_api_foundation.py tests/test_api_perimeter.py \
  tests/test_creator_studio.py tests/test_tracks_playlists.py \
  tests/test_edge_cases.py::test_expired_challenge_and_private_library
```

The focused audio/retention group returned **26 passed** and the broader
account/playback/API group **278 passed**. An earlier targeted group
returned **14 passed**, including the original-checksum test which stops
before decoder invocation. The worker-independent suite returned
**738 passed, 31 deselected, 0 failed**.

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
pytest -q -p no:cacheprovider tests \
  --ignore=tests/test_decoder_thread_budget.py \
  --ignore=tests/test_final_workflows.py \
  --ignore=tests/test_edge_cases.py \
  -k "not ($worker_cases)"
```

The backend regression reused the M48 selector. Decoder-dependent modules
and cases stayed outside that run. Commands used isolated basetemp paths and
separate test databases.

```sh
python scripts/deployment_preflight.py --apparmor-only
python scripts/bootstrap.py
python manage.py check
python manage.py migrate --check
python manage.py makemigrations --check --dry-run
python scripts/export_openapi.py --check
python scripts/export_api_reference.py --check
python scripts/validate_deployment_files.py
ruff check
ruff format --check
npm --prefix frontend run contract:check
npm --prefix frontend run build -- --outDir "$proof/dist"
docker build --target production -t nocta-m49:local .
CHROMIUM_EXECUTABLE_PATH=/usr/bin/chromium python scripts/verify_deployment.py \
  --image nocta-m49:local --ingress-only --browser --frontend-dist "$proof/dist"
python scripts/verify_recovery.py --postgres-container "$recovery_container" --stored-fixture
```

The AppArmor check identified the environment blocker. Bootstrap, migrations,
OpenAPI, reference, client manifest, Ruff and static deployment checks passed.
The final Nginx TLS drill passed the direct prepared-media HTTP checks and
**7 Chromium tests**, followed by verification of the queued upload,
matching source digest and pending verification outbox record.
The isolated encrypted recovery drill passed. It ran with `POSTGRES_HOST`
set to an absolute Unix socket directory mounted at the same path in its
disposable PostgreSQL container.

## Remaining release gates

1. On the adopted host, attest enforced worker and decoder AppArmor
   labels, Bubblewrap isolation and effective CPU, memory and PID limits.
2. Upload fresh valid and invalid audio in private staging with the
   confined worker. Verify processing or rejection, ready playback and
   seeking, failed replacement preservation, and cleanup.
3. Deliver verification and reset through the approved SMTP provider to
   the controlled inbox. Verify target-host HTTPS, monitoring and real
   alerts, off-host encrypted restore and worker handoff.

Local implementation can advance to an approved private-staging release
decision. The evidence does not establish production readiness.
