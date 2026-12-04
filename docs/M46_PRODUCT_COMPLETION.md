# M46 — Product completion

M46 starts from M45 commit `709ea880d30e95255b3a4d324c0df75ccef6f18d`.
The release worker and decoder confinement are unchanged. This milestone
defers AppArmor enforcement and verifies independent product behavior.

| Area | Status | Evidence |
| --- | --- | --- |
| Account email | VERIFIED locally | The actual Django SMTP backend authenticated and delivered verification and reset messages to a disposable STARTTLS receiver. A real 451 response caused a scheduled retry with the same Message-ID. An untrusted certificate stopped delivery before handoff. Tests covered verification, reset, single use, expiry, and log redaction. The separate Chromium auth test verified the file mailbox, reset, and session revocation. |
| Upload and cleanup | VERIFIED through the queue | Studio transferred a fresh WAV. The staging probe matched the size and SHA-256 of the private file and observed a queued version and job. An invalid-signature transfer returned 400, displayed a failure, and became cancelled. A real database rollback after file promotion previously left the source outside immediate cleanup. Completion remains safely repeatable, and cancellation, expiry, and track deletion now reclaim the source and release quota. |
| Track management | TESTED | Studio saved metadata on a private draft and kept Publish disabled before readiness. A separate rejected draft was deleted from Studio and returned 404 afterward. Ready-track publication and fresh-upload readiness are part of the future worker journey. |
| Playback and seeking | VERIFIED with prepared media | Synthetic MP3 fixtures with no jobs streamed through real Nginx TLS at 1440 and 375 px. Chromium verified private tickets, HTTP 206, seeking, private/no-store caching and internal media path isolation. PostgreSQL-backed endpoint tests covered expiry, session-bound renewal, and rate limits. |
| Playlists | VERIFIED with prepared media | Chromium created and renamed a private playlist, added two tracks, reordered them, and removed one. Order and membership were checked after a fresh sign-in. The separate M44.1 two-account browser regression passed. |
| Account isolation | VERIFIED within tested scope | A second signed-in account received 404 for private track and playlist reads and edits, private ticket issuance and streams. A public fixture remained streamable with a range request, and the internal media URL remained unavailable. |
| Production SMTP, AppArmor, and fresh processing | BLOCKED for release | Local SMTP receipt does not establish target-provider delivery. AppArmor verification remains deferred on the previously documented host boundary. A suitable host is needed to verify worker processing and playback of fresh uploads. |

## Focused commands

Used disposable PostgreSQL and the project environment. The final backend
selection passed 52 tests:

```bash
pipeline=tests/test_audio_pipeline.py
pytest -q tests/test_account_smtp.py tests/test_account_email_delivery.py \
  tests/test_email_release_integration.py \
  tests/test_auth_accounts.py::test_expired_challenge_and_wrong_purpose \
  tests/test_auth_accounts.py::test_security_events_omit_authentication_and_recovery_material \
  tests/test_creator_studio.py tests/test_upload_concurrency.py tests/test_playback_renewal.py \
  "$pipeline"::test_upload_finalization_rollback_keeps_retry_and_cleanup_consistent \
  "$pipeline"::test_ownership_status_checksum_and_private_path_contract \
  "$pipeline"::test_cancel_expire_and_interrupted_copy_release_reservations \
  "$pipeline"::test_declared_size_is_not_trusted_and_upload_limits_are_configurable \
  "$pipeline"::test_pending_jobs_limit_retry_limits_and_accounting_repair
python manage.py check
python manage.py makemigrations --check --dry-run
python scripts/validate_deployment_files.py
```

Four rollback cleanup outcomes failed before the repair. All five outcomes
passed afterward, including retrying completion. The initial wider selection
also included two existing processor-dependent tests that failed while waiting
for ready media and left them unchanged. Neither result counts as worker
verification.

From `frontend/`, the 139-operation contract and 22 focused tests passed:

```bash
npm run contract:check
npm test -- src/features/studio/data.test.js \
  src/features/library/PlaylistDetail.test.jsx src/features/library/PlaylistTrackPicker.test.jsx
```

Ruff, ESLint, Prettier, and Git whitespace checks passed. The existing
`runIntegration()` browser runner selected `real Django account lifecycle`
from the real-auth suite and `shared editor waits for displayed rows` from the
real-social suite. Each passed against isolated Django and PostgreSQL.
All seven staging browser checks and the post-browser PostgreSQL and
private-storage probes passed with the production build through the
[loopback HTTPS drill](PRODUCTION_DEPLOYMENT.md#loopback-only-private-staging-drill):

```bash
(cd frontend && npm run build)
docker build --target production -t nocta-m46:local .
CHROMIUM_EXECUTABLE_PATH=/usr/bin/chromium \
  python scripts/verify_deployment.py --image nocta-m46:local --ingress-only --browser
```

[Remaining release gates](M46_RELEASE_READINESS.md)
