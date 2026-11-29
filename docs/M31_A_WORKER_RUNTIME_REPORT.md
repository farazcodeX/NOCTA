# M31-A media worker runtime report

**BLOCKED — ENVIRONMENT REQUIREMENTS NOT AVAILABLE**

The managed Linux 6.18.57 x86-64 Builder runs as UID/GID 1000 with no effective capabilities, `NoNewPrivs=1` and seccomp mode 2. It exposes a read-only cgroup v2 mount with CPU, memory and PID controllers advertised and no subtree controllers shown. The process cgroup was `0::/`. The managed local Docker daemon uses rootless mode, cgroup v2 and driver `none`. No AppArmor profile was attached to the test container.

The real decoder smoke used synthetic audio and the actual `apps.audio.decoder` functions. Direct Builder execution failed before FFprobe. Bubblewrap 0.12.0 could not set up its UID mapping because procfs was read-only. In the local Docker container, procfs was writable and the same decoder path passed source and playback FFprobe, MP3 output and PCM waveform extraction under the repository seccomp policy. The test container used a cached userspace image, the checked-out source mounted read-only, no network, no database and the worker UID 1000:1000. It exercised decoder code with synthetic inputs. Live worker job processing, worker/decoder cgroup attachment, child process maps, negative filesystem/network checks and controlled enforcement probes remain outstanding on a suitable host.

| Bound | Configured | Visible in local container |
| --- | --- | --- |
| CPU | 1 CPU (`NanoCpus=1000000000`) | `400000 100000`, equivalent to four CPUs |
| Memory | 768 MiB | `34359738368`, equivalent to 32 GiB |
| PID/task count | 64 | `max` |

These observations show that the local runner did not apply the requested worker bounds. Filtering was active in the container process, but actual AppArmor confinement and the full seccomp policy on a release worker still require evidence. No host settings or isolation controls were changed. The existing worker launches the decoder fail-closed.

## Correction and focused evidence

The deployment preflight already compared CPU and memory. It now also requires a configured positive PID limit and a finite `pids.max` no higher than that limit. Invalid CPU periods and missing, zero or unbounded measured limits fail the comparison. The check retains the existing smoke path and failure identifiers. No runtime, policy, retry, lease, storage or upload code changed. [Preflight](../scripts/deployment_preflight.py) · [Focused tests](../tests/test_deployment_preflight.py)

| Command | Exit | Observed result |
| --- | --- | --- |
| `PYTHONDONTWRITEBYTECODE=1 /workspace/NOCTA/.venv/bin/python scripts/verify_decoder_runtime.py` | 1 | `bwrap: setting up uid map: Read-only file system`. |
| `docker start --attach "$synthetic_container"` | 2 | Decoder smoke printed its success line. An evidence-wrapper shell syntax error followed the smoke. The separate strict preflight below confirmed the successful decoder result. |
| `PYTHONDONTWRITEBYTECODE=1 /workspace/NOCTA/.venv/bin/python scripts/deployment_preflight.py --worker "$synthetic_container"` | 1 | `decoder_preflight=true`, `apparmor_enforced=false`, failures `enforced_cgroup_bounds` and `apparmor_not_enforced`. |
| `PYTHONDONTWRITEBYTECODE=1 /workspace/NOCTA/.venv/bin/python -m pytest -q -p no:cacheprovider tests/test_deployment_preflight.py` | 0 | 8 passed, 0 failed, 0 skipped in 0.03 s. These are tests of comparison and CLI behavior with mocked Docker responses. |
| `/workspace/NOCTA/.venv/bin/ruff check scripts/deployment_preflight.py tests/test_deployment_preflight.py` | 0 | Passed. |
| `docker rm -v "$synthetic_container"` and `docker rm -fv "$synthetic_container"` | 0 each | Both disposable containers removed. `docker ps --all --filter id=...` returned no matching containers. The only persistent mount was the source bind. The `/tmp` synthetic files lived on tmpfs. |

The cached local Docker image was `sha256:c22575502918abaaf8876ef57a3ffcc044c96c33e409812bf22ee5e504762846`. The main test execution and teardown results were recorded separately. Historical M30.1 decoder regressions were not rerun. [Environment preparation and release evidence checklist](M31_WORKER_RUNTIME_ENFORCEMENT.md)
