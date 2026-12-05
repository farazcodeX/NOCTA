# M34 media security hardening and verification

**Status — Implementation and focused local checks completed. Production security gate remains blocked.**

| Verification | Outcome |
| --- | --- |
| Policy files and intended transition | **POLICY AUTHORING — COMPLETE** |
| Non-loading AppArmor compilation | **NOT RUN — PARSER UNAVAILABLE** |
| Compose reference and static integration | **DEPLOYMENT INTEGRATION — VERIFIED** |
| Actual AppArmor runtime | **KERNEL ENFORCEMENT — NOT VERIFIED** |
| Observed AppArmor denial evidence | **RUNTIME DENIAL TESTS — BLOCKED — ENVIRONMENT** |

No AppArmor parser was installed or fetched. The available control plane reported both required profiles as unavailable. No kernel policy was loaded. The production image was not built or launched here. The controlled cached-image decoder smoke exercised the existing seccomp and Bubblewrap path only.

## Findings and changes

The [threat model](M34_SECURITY_THREAT_MODEL.md) covers two confirmed P1 gaps. Production configuration previously let the worker start without the dedicated profile, and preflight accepted any nonempty profile label without checking its enforcement mode. The worker also trusted job-local paths written by a decoder before reusing and publishing output. Tests reproduced the latter boundary condition with a harmless synthetic link and checked rejection before re-probe, cleanup and absence of activation. No P0 finding was confirmed. Effective profile behavior remains an open P1 release gate. P2 follow-ups are adopted-host policy compatibility and current dependency advisories for the actual release artifact. No sufficiently configured advisory scanner was available locally.

- `deploy/apparmor/nocta-media-worker.apparmor` defines parent network scope, approved execs, Bubblewrap setup and the named stacked transition, with no unconfined fallback. Outer Docker capabilities remain fully dropped. Namespace capability rules do not add capabilities to the container.
- `deploy/apparmor/nocta-media-decoder.apparmor` limits reads to the runtime, job input, guard-label check and job workspace. Writes are scoped to job output and the null device. The decoder adds no mount, capability or arbitrary executable permission and explicitly denies networking.
- `Dockerfile` installs a distinct trusted launcher executable path in the production image and keeps the final non-root user. `apps/audio/decoder.py`, `apps/audio/decoder_guard.py` and `nocta/worker_isolation.py` require the expected process labels. The launcher checks for both stacked profiles in enforce mode before opening its bounded spools or executing either allowlisted codec at its job-local path. The stack preserves the parent label required by Linux no-new-privileges, while applying a stricter layer to the launcher and codecs. A jail-local proc mount exposes the label interface, with the child policy permitting only the label path. Both subprocess environments remain cleared or explicitly constructed.
- `deploy/compose.production.yaml` attaches the required worker policy by default. `deploy/compose.apparmor.yaml` is a no-op compatibility overlay so existing commands cannot duplicate or replace the required label. `nocta/settings/production.py` enables the guard unconditionally for the production decoder. `apps/audio/management/commands/process_audio.py` rejects missing or non-enforcing parent mode before taking work.
- `apps/audio/services.py` validates all decoder-produced paths before relevant reuse and checks the scratch budget without following links. `apps/audio/storage.py` uses a no-follow, non-blocking open and verifies the regular single-link file descriptor before copying. The storage checksum is still verified before activation. Claims, leases, upload permissions and cleanup behavior retain their existing sequencing.
- `scripts/deployment_preflight.py` distinguishes unavailable, missing, complain, enforce and unreadable host state, rejects unexpected attachments or added capabilities, and requires a guarded synthetic decoder for a positive attestation. `scripts/verify_decoder_runtime.py` generates the test WAV in Python and supports the guarded smoke. `scripts/verify_deployment.py` checks the host gate before creating disposable production-topology fixtures. `scripts/validate_deployment_files.py` checks the required Compose profile.
- `tests/test_deployment_preflight.py`, `tests/test_decoder_confinement.py` and `tests/test_audio_pipeline.py` cover changed boundaries. `deploy/README.md`, `docs/PRODUCTION_DEPLOYMENT.md` and the two M34 reports document operator and verification requirements.

The focused authorization review found no demonstrated IDOR in checked paths. Existing Django settings, visibility checks, signed-ticket rules and internal Nginx delivery were preserved. No code changes were needed for those boundaries based on the evidence reviewed.

## Focused checks

The interpreter below is `/workspace/NOCTA/.venv/bin/python`. The tests used `DJANGO_SETTINGS_MODULE=nocta.settings.test` and disabled the pytest cache provider. The PostgreSQL checks used only disposable PostgreSQL 17.12 over loopback.

| Check | Result |
| --- | --- |
| `python -m pytest -q -p no:cacheprovider --basetemp ../evidence/local-pytest tests/test_deployment_preflight.py tests/test_decoder_confinement.py tests/test_audio_worker_shutdown.py tests/test_configuration.py tests/test_api_foundation.py::test_correlation_and_log_formatter_do_not_leak_request_data` | Exit 0. 76 passed, 0 failed/skipped, 11.61 s. |
| `python -m pytest -q -p no:cacheprovider --basetemp ../evidence/preflight-final tests/test_deployment_preflight.py tests/test_decoder_confinement.py` | Exit 0 after the final capability/image guard refinement. 35 passed, 0 failed/skipped, 0.11 s. |
| `python -m pytest -q -p no:cacheprovider --basetemp ../evidence/output-final tests/test_decoder_confinement.py::test_nonregular_or_linked_decoder_outputs_are_rejected` | Exit 0. 3 passed, 0 failed/skipped, 0.04 s, after preserving the preexisting missing-file handling. |
| `bash ../evidence/postgres-checks.sh` | pytest exit 0. 27 passed, 0 failed/skipped, 19.40 s. First run had 26 passes and one new test assertion expecting the wrong terminal state. The corrected assertion verifies the existing `rejected` behavior. |
| `python scripts/validate_deployment_files.py` | Exit 0. Base and compatibility overlay render with the required profile. |
| `python scripts/deployment_preflight.py --apparmor-only` | Exit 1 as expected. Both profiles unavailable. |
| `python scripts/verify_deployment.py --local-drill` | Exit 1 at the mandatory AppArmor host gate before creating resources. |
| `python scripts/verify_decoder_runtime.py` inside the existing cached creator test image | Exit 0 with no network, read-only root, cap-drop ALL, no-new-privileges and repository seccomp. Actual synthetic FFprobe, MP3 and PCM succeeded without M34 AppArmor. |
| Ruff lint, format and Git whitespace validation | Exit 0 for the changed paths. |

The PostgreSQL suite ran `tests/test_playback_renewal.py`, `tests/test_upload_concurrency.py`, library owner scope and private-playlist editor scope in `tests/test_tracks_playlists.py`, and audio upload ownership, path traversal, malformed probe fields and nonregular output rejection in `tests/test_audio_pipeline.py`. It also checked quota release and media cleanup in `tests/test_security.py`. Exact IDs and commands are recorded in `../evidence/pg-command.log` relative to the worktree root. The PostgreSQL container, anonymous volume and fixture paths were removed with separate cleanup exit 0. The decoder smoke container was confirmed absent.

## Host installation and verification

On an approved, disposable AppArmor Linux host with the target parser and policy feature set, capture its parser and kernel versions. Compile without loading and without using or writing cache. Preserve each exit code and warning.

```sh
apparmor_parser --version
apparmor_parser -Q -K deploy/apparmor/nocta-media-decoder.apparmor
apparmor_parser -Q -K deploy/apparmor/nocta-media-worker.apparmor
```

After review, the approved host operator can load the two profiles and verify their live modes. Run the host checks in the local Docker host's security namespace. Read access to its AppArmor status interface is needed. Keep unapproved hosts and complain-mode policy out of production use.

```sh
sudo apparmor_parser -r -K deploy/apparmor/nocta-media-decoder.apparmor
sudo apparmor_parser -r -K deploy/apparmor/nocta-media-worker.apparmor
python scripts/deployment_preflight.py --apparmor-only
```

Start the reviewed **production-target** image using the production Compose file on the disposable host only after both mode checks pass. Run `python scripts/deployment_preflight.py --worker "$worker_id"`. Require the positive guarded decoder plus the existing isolation/cgroup gates. Observe the actual worker and decoder labels and expected permissions through a complete synthetic job. Validate known benign input read, output write, denied file access outside the workspace, denied network use and denied unexpected executable use under the live profiles. Exercise missing and complain mode independently in the approved disposable setup. Record denial and cleanup evidence. The present static results do not validate kernel parser compatibility, transition, mounted path resolution, AppArmor feature availability, runtime denials or effective resource enforcement.

## Git and operational boundaries

M33 baseline `5a67158e6f9affe129a797cc1d816bdd8a87712e`. Isolated local branch `feat/backend-m34-security-hardening`. The post-commit receipt records the final tree and exact paths. The M30 claim algorithm, M30.11 diagnostics, M30.12 inventory, frontend, hosting workflows, M13.5 and PR #28 remain outside this change. No production operation, deployment, push, PR, hosted CI or host policy change occurred.
