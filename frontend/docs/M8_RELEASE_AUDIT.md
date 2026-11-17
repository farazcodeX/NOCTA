# M8 release audit

## Scope and baseline

Implementation is on `feat/frontend-m8-notifications`, created from verified main
`c6c8d11`, which merges approved M7 refinement `0d7fc4d` in PR #23. This is not a
stacked M7 branch. M8's PR target is main. No merge, reset or rebase is authorized
or performed. Current M7 appearance remains the permanent visual baseline.

The production feature uses real persisted notifications and existing services.
Only supported event types are exposed; no fake UI arrays, system announcements,
reply model or playlist-interaction events. Publication fanout is the justified
backend extension. Read/count/filter ownership and policy are server enforced.

## Hosted-CI overflow follow-up

The supplied hosted log reported 9/10 notification tests passing, with horizontal
overflow at 375px/light after switching to 200% text. A focused local reproduction
with a corrected route wait measured a 398px document in a 375px viewport. The
Notifications heading's intrinsic width kept its flex child from shrinking.

The feature header now allows that child to shrink within its container and wraps
long heading text, matching the existing library/profile heading treatment. No
font scaling is suppressed and no overflow is hidden. Normal-size styling,
materials, navigation, backend and API are unchanged.

The route helper now waits for the actual destination heading rather than any
visible h1. Previously, a cached track heading could satisfy the wait before
Notifications committed, so the overflow assertion sometimes measured the old
page. The test also waits for fonts and keeps the original strict document-width
limit, with element geometry included in failure messages. Six additional captures
show 200% text at 375/768/1440 in both themes.

Fresh verification: the focused 375px/light case passes, the full notification
runner passes **10/10**, and `npm run check` passes **95 unit tests**, lint, format,
source/contract validation and production build. This is local Linux Chromium
verification; a new hosted result is not inferred from it.

## Full backend gate: not green in this cloud runtime

`.venv/bin/python scripts/check_backend.py` passed Ruff, formatting and Django
system/database checks, then its full pytest step returned **413 passed, 44 failed**.
A separate, detached, clean worktree of main `c6c8d11` returned **404 passed,
44 failed**. The sets of failing test identifiers match exactly; M8 introduces
nine passing tests and no new failure in that comparison. The temporary baseline
worktree was removed after verification.

Failures include audio ingestion/release/security workflows dependent on the
native decoder runtime. The decoder preflight explicitly reports:
`bwrap: setting up uid map: Read-only file system`. No sandbox, security check or
assertion was disabled to obtain a pass. The full backend gate is therefore
**blocked here**, not claimed passed. Run it again in the supported production/
CI decoder environment before release.

Because that helper stops on pytest failure, migration drift and strict OpenAPI/
API-inventory checks were also executed independently and passed. The selected
M8/accounts/social/catalog contract regression run separately passed 226 tests.
Final frontend checks passed: 95 unit tests, ten M8 real browser journeys,
48 prior real integration tests and 48 shell browser tests. Production build,
formatting, source validation and contract checks passed. Detailed commands are
in M8_REPORT.

## Delivery and hosted checks

Implementation commit `2396c7f` was successfully pushed to
`origin/feat/frontend-m8-notifications`. The subsequent `gh pr create` command
targeted `main` with the prepared M8 description and failed with
`Post "https://api.github.com/graphql": Forbidden`. No PR was created and nothing
was merged. Hosted CI status could not be verified through this blocked API.

The GitHub API preflight (`gh api repos/farazcodeX/NOCTA --jq .default_branch`)
returns `Forbidden`. A successful Git push is not proof of PR creation or hosted
CI. The final delivery response records the pushed commit and the actual PR
creation result. No merge will be performed. If API access remains blocked, use:

https://github.com/farazcodeX/NOCTA/compare/main...feat/frontend-m8-notifications?expand=1

The existing required frontend integration matrix now includes notifications and
its FFmpeg fixture prerequisites. This is configuration, not evidence that hosted
CI ran or passed. Browser verification is Linux system Chromium only; Safari,
Firefox and physical devices remain unverified.

## Deployment

Apply normal Django migrations, including social 0004, before serving the new API
and frontend build. Existing rows are preserved. No historical publication-alert
backfill, new secret, environment variable, dependency or external service.
The new index/constraint migration can lock the notification table; schedule normal
migration review for a large deployment. A rollback must first account for M8
publication rows before restoring the legacy target-kind constraint; do not assume
a populated database can simply reverse this schema migration. Synchronous publication fanout remains
O(followers), batched at 500, and needs reassessment for very large audiences.

Keep the approved M7 design and existing memory-only session architecture in all
future milestones. A document reload signs out locally by design; notification
read state remains persisted and is recovered after signing in again.

## Reproduced baseline failure identifiers

Both full-suite runs report these same 44 identifiers:

```text
tests/test_audio.py::test_formats_pipeline_and_seek[aac]
tests/test_audio.py::test_formats_pipeline_and_seek[flac]
tests/test_audio.py::test_formats_pipeline_and_seek[m4a]
tests/test_audio.py::test_formats_pipeline_and_seek[mp3]
tests/test_audio.py::test_formats_pipeline_and_seek[ogg]
tests/test_audio.py::test_formats_pipeline_and_seek[opus]
tests/test_audio.py::test_formats_pipeline_and_seek[wav]
tests/test_audio_pipeline.py::test_cleanup_protects_referenced_files_and_dry_run_does_not_create_storage
tests/test_audio_pipeline.py::test_corrupt_and_truncated_audio_are_never_ready
tests/test_audio_pipeline.py::test_decoder_cannot_read_application_files_or_host_network
tests/test_audio_pipeline.py::test_explicit_sessions_validate_real_formats_and_charge_actual_bytes[aac]
tests/test_audio_pipeline.py::test_explicit_sessions_validate_real_formats_and_charge_actual_bytes[flac]
tests/test_audio_pipeline.py::test_explicit_sessions_validate_real_formats_and_charge_actual_bytes[m4a]
tests/test_audio_pipeline.py::test_explicit_sessions_validate_real_formats_and_charge_actual_bytes[mp3]
tests/test_audio_pipeline.py::test_explicit_sessions_validate_real_formats_and_charge_actual_bytes[ogg]
tests/test_audio_pipeline.py::test_explicit_sessions_validate_real_formats_and_charge_actual_bytes[opus]
tests/test_audio_pipeline.py::test_explicit_sessions_validate_real_formats_and_charge_actual_bytes[wav]
tests/test_audio_pipeline.py::test_idempotent_initiation_completion_and_single_job
tests/test_audio_pipeline.py::test_replacement_activation_and_failed_replacement_preserve_playback
tests/test_audio_pipeline.py::test_session_bound_tickets_revoke_immediately_and_reject_cross_session
tests/test_audio_pipeline.py::test_signature_or_decoder_rejects_invalid_media[RIFF0000WAVEcorrupt]
tests/test_audio_pipeline.py::test_transient_timeout_retries_keep_original_and_allow_bounded_manual_retry
tests/test_audio_pipeline.py::test_waveform_resolution_is_configurable_and_private
tests/test_decoder_thread_budget.py::test_runtime_with_large_inherited_thread_stacks
tests/test_decoder_thread_budget.py::test_wide_cpu_filtering_under_existing_address_space_limit
tests/test_edge_cases.py::test_artist_discovery_excludes_own_taken_down_music
tests/test_edge_cases.py::test_discovery_artists_playlists_and_social_lists
tests/test_edge_cases.py::test_full_ranges[bytes=-99999999]
tests/test_edge_cases.py::test_full_ranges[bytes=0-99999999]
tests/test_edge_cases.py::test_full_ranges[bytes=0-]
tests/test_edge_cases.py::test_head_ignores_range_per_http_semantics
tests/test_edge_cases.py::test_if_range_and_production_delegation
tests/test_edge_cases.py::test_invalid_ranges[bytes=-0]
tests/test_edge_cases.py::test_invalid_ranges[bytes=0-1,3-4]
tests/test_edge_cases.py::test_invalid_ranges[bytes=10-1]
tests/test_edge_cases.py::test_invalid_ranges[bytes=999999999-]
tests/test_edge_cases.py::test_invalid_ranges[bytes=]
tests/test_edge_cases.py::test_invalid_ranges[bytes=bad]
tests/test_edge_cases.py::test_invalid_ranges[items=0-1]
tests/test_edge_cases.py::test_playback_ticket_expiry
tests/test_edge_cases.py::test_scoped_playback_ticket_and_revocation
tests/test_final_workflows.py::test_artist_playlist_listener_social_and_failed_replacement
tests/test_final_workflows.py::test_copyright_takedown_independent_appeal_and_account_restore
tests/test_security.py::test_delete_releases_quota_and_queues_storage_cleanup
```
