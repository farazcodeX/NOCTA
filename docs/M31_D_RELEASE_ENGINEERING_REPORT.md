# M31-D release engineering report

**PARTIAL.** The local shutdown behavior and production Compose configuration were verified. A full worker handoff, runtime enforcement and rollback on the adopted platform remain release gates.

The audio command previously had no cooperative SIGTERM handling, so a Compose stop could interrupt a claimed job. Continuous mode now finishes its current cycle on SIGTERM and stops before looping again. A signal received while updating the pre-claim heartbeat prevents that claim. `--once` retains its original behavior. Compose now provides 15 minutes before escalation. The worker lease, lock order, retry and state transitions remain the same.

| Command | Exit | Result |
| --- | --- | --- |
| `DJANGO_SETTINGS_MODULE=nocta.settings.test PYTHONDONTWRITEBYTECODE=1 /workspace/NOCTA/.venv/bin/python -m pytest -q -p no:cacheprovider tests/test_audio_worker_shutdown.py` | 0 | 3 passed, zero failed or skipped, pytest 0.03 s, wall 1.037 s. |
| `DJANGO_SETTINGS_MODULE=nocta.settings.test PYTHONDONTWRITEBYTECODE=1 /workspace/NOCTA/.venv/bin/python scripts/validate_deployment_files.py` | 0 | Compose rendering and assertions passed, wall 0.474 s. The script removed its temporary fixture directory. |

The signal tests delivered SIGTERM to the real command's handler with controlled processing and cache callbacks. They did not run a media job or demonstrate container signal forwarding on the adopted host. The validator rendered both worker configuration variants with disposable settings, including init, shutdown grace and the AppArmor overlay. No release services were started.

M31 adds no migration files or model changes compared with M30.16. This leaves the schema unchanged at that baseline. The [release runbook](M31_RELEASE_ENGINEERING.md) gates every later rollout on the actual pending migration plan, matching immutable images, separation of worker generations, and a reviewed rollback or restore target. No production access occurred.
