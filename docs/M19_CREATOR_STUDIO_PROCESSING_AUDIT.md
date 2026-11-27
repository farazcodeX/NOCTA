# Creator Studio processing reliability

## Findings

1. **Confirmed replacement ordering defect.** A synthetic WAV candidate exhausted
   three transient attempts. A subsequent replacement processed and became active.
   On the M18 implementation, retrying the first upload returned 202 where the
   version-order regression expected 409. Lease tokens only distinguish attempts
   for one job. The owner/track-locked retry path now checks the active media
   generation, and the worker retires already-queued obsolete retries before
   decoding. The superseded original remains eligible for normal retention.
2. **Decoder output crossed the process memory boundary.** The M18 subprocess
   runner captured all stdout and stderr in Python memory. A decoder address-space
   limit does not cover its parent. The new runner spools streams to anonymous
   per-attempt files under the decoder file-size limit, retains the first 256
   diagnostic bytes for private classification, and reads at most 64 KiB plus one
   sentinel byte for structured output. The probe requests a fixed set of numeric
   fields and stream identifiers. A controlled 64 KiB-plus-one response tested the
   rejection boundary. No raw diagnostic is returned to uploaders.
3. **Worker service lacked a PID limit.** Production Compose already specifies
   one CPU and 768 MiB per worker. A three-second synthetic WAV probe, stereo MP3
   encode and re-probe took 0.45 s, reached 11 sampled tasks and 28,264 KiB child
   maximum RSS, and produced 48,944 bytes. This is one short sample. The new
   configurable `NOCTA_WORKER_PIDS_LIMIT` defaults to 64 tasks per worker,
   allowing headroom above the measured sequential pipeline and its supervisors.
   It belongs in the Compose interpolation environment.
4. **Output verification and failure handling.** The worker checks the MP3 codec
   explicitly and compares actual mono 8 kHz PCM byte length to inspected source
   duration using the existing one-second/2% tolerance. File size must be even
   and waveform extraction requires samples. These checks supplement, rather
   than establish, decoder correctness. Signals, timeouts and recognizable
   infrastructure errors retain the source under bounded retry. Invalid media is
   rejected. Existing session states and response fields are retained.

## From upload to playback

`apps/audio/upload_views.py` authenticates requests. `uploads.py` locks the
verified active owner and eligible track, checks moderation, declared bytes,
available user quota, idempotency and pending work. A track has one pending
session. Defaults are three concurrent uploads and three pending jobs per owner,
100 MiB per file, one-hour upload TTL and 1 MiB reservation overhead. Multipart
content goes through a bounded chunk copy with SHA-256, observed size, declared
size and initial signature checks. Neither the filename nor supplied MIME type
is a decoder argument. `storage.py` generates private keys, rejects unsafe path
components and opens media via no-follow directory descriptors.

Completion promotes staging to an opaque original, creates the candidate
MediaVersion and its unique ProcessingJob, and queues the upload. A first upload
may have a queued AudioAsset without playable active media. A replacement
keeps the previous active version. Completion is idempotent. In `services.py`
each process_audio process claims one job with PostgreSQL SKIP LOCKED, assigns
a UUID token and a 15-minute lease, commits, and decodes outside the lock.
Idle polling sleeps two seconds. A later worker can reclaim an expired lease.
Output keys include the attempt token. Activation checks that token under
account, track and job locks, rechecks eligibility, adjusts quota and switches
the active pointer in one transaction. It does not publish. After three failed
automatic attempts, transient failure keeps the original and permits at most
three explicit retries. Invalid media releases the reservation and marks the
original for garbage collection. Queue backoff defaults to five seconds times
two to the attempt number, bounded at exponent three.

## Validation and isolation

FFprobe inspects actual bytes from the read-only input. Demuxers are restricted
to MP3, WAV, FLAC, AAC, MOV/MP4 and Ogg. Accepted codecs are MP3, AAC, FLAC,
Vorbis, Opus and the configured PCM WAV variants. Require one audio stream,
allow attached artwork, exclude other streams, and strip tags/artwork. Require
finite positive duration up to 3,600 seconds, 8–384 kHz, 1–8 channels and
positive bitrate up to 50 Mbit/s. Recheck the original checksum before use.
Compatible MP3 is remuxed; other input is encoded to 44.1 kHz stereo at 128
kbit/s by default. FFmpeg exits on decode errors, the rendition is re-probed
and decoded to PCM, and the stored waveform uses at most 1,000 peaks by default.
A ready pointer is written only after derivative checks and storage checksum.

Bubblewrap exposes runtime files, a read-only input and one writable attempt
directory. It clears the environment and isolates network and PID namespaces.
The media commands use fixed argument arrays, file/pipe protocols and no stdin.
FFmpeg codec/filter pools are explicitly constrained. FFprobe has 20 seconds,
encoding 480 seconds, PCM decode 120 seconds. subprocess.run kills and waits for
the supervisor on timeout; namespace parent death terminates its children.
A controlled timeout test checks for a delayed child write. Inside the namespace,
prlimit reported 512 MiB address space, 600 CPU seconds, 256 MiB maximum file
size and 64 descriptors. Stack size is configured at 8 MiB. These are
per-process/per-file controls. Aggregate scratch is checked after decoding.
The media volume still needs external capacity monitoring and a filesystem quota.
The separate 64 MiB container /tmp mount is not a quota on the media volume.

TemporaryDirectory removes normal and failed attempt work. A hard-killed process
can leave orphan files. Existing cleanup_media uses retention (default one day),
references and active-job checks before deleting eligible files, with a dry-run
mode. It can leave empty work directories. Concurrent workers have independent
attempt directories. No general-purpose deletion or cleanup was performed.
Existing staff media health, job state, retry counts and heartbeat remain the
operational surfaces. The 120-second heartbeat is refreshed between jobs and
can expire during a long valid decode.

## Deployment evidence

The pinned Python 3.12 image installs FFmpeg, Bubblewrap and util-linux. Worker
runs as 1000:1000 with init, read-only root, cap-drop ALL, no-new-privileges,
scoped seccomp, private backend network, writable media volume, no published
port, and restart unless-stopped. Optional AppArmor is host-dependent. The email
worker has separate configuration. Synthetic Compose rendering produced CPU 1,
memory 805306368, PID cap 64, and the expected mounts and security options.

The local cached CI image ran real media and PostgreSQL tests without rebuilding.
Direct host Bubblewrap could not set up its UID map; the container path worked.
The local rootless Docker daemon reported cgroup driver none. In-container
cpu.max was 400000/100000, memory.max was 34359738368, and pids.max was max
despite requesting the production limits. Thus only the process rlimits and
namespace behavior were demonstrated locally. Before release, the operator
must check the actual worker's cgroup v2 CPU, memory and PID values, host
namespace/LSM support, mount quota and free space, and process an owned
synthetic upload to ready under the deployed image. Compare measured peak
tasks across representative media before lowering the setting.

## Focused verification

The local runner at /tmp/m19-check.sh used git ls-files and tar to mount the
current source read-only in the cached nocta-creator-test:ci image. It made a
disposable postgres:17-alpine database, supplied the existing pytest packages,
and ran the following tests with production-style restrictions. Its first
invocation found pytest absent from the image; mounting the existing test
dependencies resolved the environment issue.

```sh
/tmp/m19-check.sh tests/test_audio_pipeline.py::test_superseded_failed_candidate_cannot_retry
/tmp/m19-check.sh tests/test_audio_pipeline.py tests/test_audio.py
/tmp/m19-check.sh tests/test_audio_pipeline.py::test_resource_termination_retains_source_and_cleans_attempt tests/test_audio_pipeline.py::test_decoder_runtime_limits_and_timeout
.venv/bin/ruff check apps/audio/{decoder,services,uploads}.py tests/test_audio_pipeline.py
.venv/bin/ruff format --check apps/audio/{decoder,services,uploads}.py tests/test_audio_pipeline.py
.venv/bin/python manage.py check
git diff --check
```

The first implementation treated high FFmpeg error statuses as infrastructure
failures and the test used an unavailable Python resource module in the minimal
jail. The truncated-media regression caught the classification error. Classify
specific signal statuses, and read actual limits with prlimit inside the jail.
The existing assertions remain. Tests cover the seven families, invalid
signatures, truncation, competing claims, timeout, retry, cancellation, quota,
cleanup, replacement, stale-token fencing, draft publication and stream access.
No hostile decoder corpus, live load test, full backend suite, unrelated milestone
suite, migration or frontend checks were required. Pathological metadata,
extreme durations and all unusual stream layouts were not exhaustively exercised.

Compose render used synthetic paths:

```sh
NOCTA_IMAGE=nocta-creator-test:ci NOCTA_RUNTIME_ENV_FILE=/dev/null NOCTA_MIGRATION_ENV_FILE=/dev/null NOCTA_DB_ADMIN_PASSWORD_FILE=/tmp/example-secret NOCTA_MEDIA_DIR=/tmp/example-media NOCTA_STATIC_DIR=/tmp/example-static NOCTA_TLS_DIR=/tmp/example-tls docker compose -f deploy/compose.production.yaml config --format json
```

The cached image reported FFmpeg and FFprobe 7.1.5-0+deb13u1, Bubblewrap
0.12.0 and util-linux prlimit 2.41.5. The final focused suite also injected
probe reports for nonfinite/over-limit duration, rate, channels, unsupported
codec, numeric overflow, malformed stream/disposition data and duplicate audio
streams. Invalid probe schema and overflow now fail as invalid media. These are
parser-boundary tests; they do not claim exhaustive container-fuzz coverage.

The safe sizing fixture was generated with
`ffmpeg -nostdin -v error -f lavfi -i sine=duration=3 -y /tmp/nocta-m19-measure/source.wav`.
The namespace and limit checks used the production decoder launcher inside
the cached container. No source image rebuild, production rollout, live load
test, remote Git operation or hosted CI was used.

On a deployed cgroup-v2 host with the normal release interpolation environment,
the following read-only check should show a CPU quota/period ratio of 1,
805306368 memory bytes, and 64 tasks (or the configured override). Check the
effective ancestor bounds as well. A missing controller or an unlimited value
requires host configuration review before accepting the deployment.

```sh
docker compose -f deploy/compose.production.yaml exec -T worker cat /sys/fs/cgroup/cpu.max /sys/fs/cgroup/memory.max /sys/fs/cgroup/pids.max
```

Final result: 50 passed, zero failed in 26.91 seconds across test_audio_pipeline
and test_audio. Ruff lint and formatting, Django system checks, Compose
rendering and Git whitespace checks passed. Production host enforcement remains
an operator verification dependency.
