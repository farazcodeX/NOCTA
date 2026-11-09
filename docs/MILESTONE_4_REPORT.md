# Milestone 4 implementation and verification report

Completed 2026-11-09. Scope: backend audio infrastructure only; Milestone 5 has not started.

## Repository and baseline

Starting branch: `feat/milestone-3-tracks-playlists`, commit `fa135986f692cce77a2b82021a78dc309a604def`. Delivery branch: `feat/milestone-4-audio-pipeline`. The final implementation commit is the commit containing this report (`git rev-parse HEAD` after checkout); the handoff includes its exact hash. Only this new branch is pushed. Historical milestone refs are preserved.

Before implementation, `UV_CACHE_DIR=/workspace/.cache/uv uv run python scripts/check_backend.py` passed **245 tests, 0 failed, 0 skipped** in27.61seconds, Ruff, formatting, system/database checks, migration drift and strict OpenAPI validation. The actual M3 schema contained **78 operations**, rather than the brief's reported70. The final schema contains **85 operations: all78 retained, seven additions**, no removed paths/methods. Source diff and the complete regression suite preserve accounts, artist attribution, profiles, catalog/publication and revision-protected playlists.

No historical migration was edited and no new Django project, task broker, Python dependency, frontend or later-milestone product feature was introduced. Bubblewrap and util-linux are added to Docker/CI's existing FFmpeg runtime packages. The existing PostgreSQL leased-job queue was extended rather than adding Celery/Redis for duplicate scheduling infrastructure.

## Uploads, validation and quotas

The explicit owner-only upload session API supports initiation, whole-file multipart content, idempotent completion, status/results, cancellation, eligible retries and replacement. The original audio API remains a compatibility wrapper. API request processing counts bytes, checks signatures and optional checksums, and performs no FFprobe/transcoding. Actual count must equal the declared bounded size; source SHA-256 is computed by the server. Filenames/MIME cannot select paths or establish validity. A failed/interrupted transfer releases its reservation and must use a new session; this milestone does not implement resumable chunks.

Real synthetic MP3, WAV, FLAC, AAC, M4A, Ogg Vorbis and Ogg Opus fixtures pass through the worker. FFprobe validates container/codec, one audio stream, duration, rate, channel count and bitrate; full decoding and output reinspection reject malformed/truncated data. Source checksums are rechecked before work. Attached artwork is stripped, not extracted. Existing safe standalone artwork upload remains available.

Account row locks serialize reservations, including concurrent initiation. Initiation reserves source size +1MiB, the worker expands for expected output, and successful activation charges actual original + rendition + serialized waveform bytes. Superseded versions remain charged during retention. Permanent invalid media/cancellation releases the ledger; transient terminal failures retain charged originals for bounded retry. Defaults are100MiB original,3600seconds,1GiB account quota,three pending sessions/jobs, configurable through settings/account quota. `reconcile_media` detects drift and `--repair` safely repairs within quota.

## Processing and isolation

`process_audio` is a separate durable PostgreSQL worker with skip-locked claims,15-minute leases, unique per-attempt output names and fencing on activation. Three automatic attempts use bounded exponential delay; three explicit retries are available for eligible transient failures. Expired leases recover interrupted work; cancellation fences active work. At-least-once execution with fenced activation is the guarantee.

Native FFmpeg/FFprobe version tested: **7.1.5-0+deb13u1**. Docker image version: **5.1.9-0+deb12u1**. Compatible MP3 is remuxed without reencoding; other formats become44.1kHz stereo128kbit/s MP3 by default. Metadata/artwork is stripped; source/output SHA-256, safe probe metadata, bit depth when available, rendition profile and bytes are recorded. Output duration tolerance is max(1second,2%). A full mono8kHz decode produces bounded-memory normalized waveform peaks (default<=1000).

Bubblewrap isolates user/mount/PID/network namespaces, clears environment, excludes application/credentials/other media and mounts only runtime libraries, one read-only input and a bounded writable workspace. It does not mount /proc. Subprocesses use argument arrays and hard timeouts; prlimit applies512MiB address-space,600CPU seconds,256MiB file size and64 descriptors. Actual isolation tests prove application-file, secret-environment and host-network denial. There is no unsandboxed fallback.

The Compose worker is non-root, read-only, no-new-privileges, cap-drop ALL with CPU/memory bounds and a scoped seccomp policy derived from Moby's default. Default Docker policy blocked namespace operations; narrowly permitting namespace/mount syscalls under this non-root/no-capability configuration enabled actual sandboxed decoding. Default-deny and unrelated syscall restrictions remain; the profile/license/source are tracked. No privileged container, SYS_ADMIN capability or unconfined policy is used.

## Storage, versions and cleanup

Private local storage is the implemented backend. Opaque server keys, private directories, bounded atomic writes, checksum helpers and no-follow regular-file reads centralize file access. Original, staging, playback and workspace trees are separate. No public media route or original-download URL exists. Future object storage has an adapter boundary; an actual adapter and alternative delivery implementation remain future work.

AudioAsset remains the compatible active pointer. MediaVersion retains candidates/history. A successful candidate atomically activates only after all validation, rendition, waveform and accounting work succeeds. Previous published playback stays ready during candidate work and failure. Successful processing does not publish a draft or change visibility. Existing track/playlist publication/readiness policy is retained.

`cleanup_media --dry-run` previews expiry, retention and orphan handling without creating directories, changing database state or deleting files. Cleanup releases abandoned uploads, retires obsolete/terminal versions after retention (default24hours), protects active/charged references and sweeps stale partial/work files. It is idempotent; schedule it and reconciliation operationally. Staff receive read-only upload/version/job admin metadata, queue counts and shared-cache worker heartbeat; existing readiness checks cover database/storage without requiring the optional worker to be live.

## Playback and actual delivery

Session-bound v2 tickets include track/user/session/token-version/password fingerprint, configurable5–120second TTL (default60). Every new stream request checks the live unrevoked AuthSession and current catalog policy. If a JWT accompanies the ticket it must match that exact session. Logout/revocation denies subsequent ticket requests immediately; replay within a live session/TTL is possible, and already delivered/in-flight bytes cannot be recalled. Earlier v1 tickets are invalidated. Log query strings nowhere; deploy HTTPS.

Nginx1.30.6 was tested as the actual delivery layer, with Gunicorn authorizing and an independent worker processing real synthetic uploads. Internal protected locations deliver private volume files using X-Accel-Redirect; a separate HEAD location disables range processing for HEAD. GET200/full body, GET206 closed/open/suffix/sequential ranges, exact byte offsets/lengths, invalid/multiple/unsatisfiable416, matching/stale If-Range, HEAD200/full length/no body, audio MIME and private,no-store were all verified over real HTTP. Direct internal access returned404. Private unauthenticated playback, cross-session ticket use, logout and actual ticket expiry were denied. Explicit publication then enabled public ready playback.

Nginx supplies static-file ETag/Last-Modified after handoff; local development uses the active version UUID ETag. Clients must use the validator returned by their current delivery layer. No shared caching, CDN, HLS, adaptive bitrate or public immutable caching is claimed.

## Verification evidence

Commands run from the repository (private local environment loaded by existing helpers):

```sh
UV_CACHE_DIR=/workspace/.cache/uv uv run python scripts/check_backend.py
.venv/bin/python scripts/verify_media_http.py
.venv/bin/python manage.py spectacular --file /tmp/nocta-m4-final.yaml --validate --fail-on-warn
docker build --secret id=proxy_ca,src=/etc/ssl/certs/ca-certificates.crt -t nocta-m4-test .
docker run --rm --read-only --tmpfs /tmp:mode=1777 --cap-drop ALL \
  --security-opt no-new-privileges:true \
  --security-opt seccomp=/workspace/NOCTA/deploy/media-worker-seccomp.json \
  --entrypoint python nocta-m4-test scripts/verify_decoder_runtime.py
docker compose config --quiet
git diff --check
```

Final complete suite: **273 passed,0 failed,0 skipped,37.63seconds** (245baseline +28new cases). Ruff and formatting passed (101Python files including the subsequent runtime smoke helper), Django checks passed, no migration drift, strict schema validation passed. A focused real-decoder regression run also passed61cases before the final full run.

New test coverage includes seven real formats, dishonest size/checksum, signatures/truncation, ownership/privacy, idempotency, interruptions, expiry/cancellation, path/symlink protection, actual sandbox isolation, successful/failed replacements, timeout/retry limits, stale lease/cancel fencing, original tampering, pending-work limits, reconciliation, cleanup/dry-run safety, session tickets, waveform bounds and PostgreSQL concurrent quota enforcement.

The representative PostgreSQL upgrade test migrates audio back to M3 schema, creates existing account/artist/AuthSession/published track/ready asset/job/playlist collaborator/ordered item/revision rows, then applies0003. It verifies ready version/job backfill, unchanged keys/bytes/waveform/quota and unchanged session, publication timestamp, artist/collaborator/item/revision relationships. Development migrations also applied successfully. Production rollback should use a coordinated database/media backup after new versions exist.

Three baseline fixture setups were updated, with every original assertion retained: two playback-ticket fixtures now issue real AuthSession-backed JWTs; the worker-attempt-limit fixture queues a fresh initial upload rather than mutating an already-ready asset. The separate replacement regression proves failures preserve ready playback. No baseline test was deleted, skipped or weakened.

The real HTTP helper creates/drops its own PostgreSQL database and temporary private files/container/server, so it cannot consume unrelated queued jobs. It requires CREATE DATABASE and Docker access. The runtime helper independently proves actual probe/transcode/output-probe/PCM waveform execution in the built hardened image without a database.

## Limits and deployment requirements

- Single-host private volume; no object-storage adapter, CDN or multi-host storage deployment is implemented.
- Whole-file uploads restart after interruption; no chunk resume. Default shared30/hour upload/status budget requires conservative polling or operator tuning.
- Linux unprivileged namespaces and compatible host security policy are required. Validate runtime smoke checks on each target; isolation failures remain failures. Maximum-length/concurrent production capacity has not been load-certified.
- Database-backed DRF rate limits are approximate; database quota/pending constraints provide hard bounds. Schedule cleanup/reconciliation and monitor disk space, queue age and failures.
- Provision TLS, query-string-safe ingress logs, decoder patching, durable volume permissions/capacity, backups and monitoring before production. Local HTTP verification is not a TLS/load/security certification.
- Embedded artwork extraction, loudness normalization, additional renditions and advanced delivery remain deferred. No M5 feature or frontend was started.

## Changed files

- `.env.example`
- `.github/workflows/backend.yml`
- `Dockerfile`
- `README.md`
- `apps/audio/admin.py`
- `apps/audio/authentication.py`
- `apps/audio/cleanup.py`
- `apps/audio/decoder.py`
- `apps/audio/management/commands/cleanup_media.py`
- `apps/audio/management/commands/process_audio.py`
- `apps/audio/management/commands/reconcile_media.py`
- `apps/audio/migrations/0003_processingjob_available_at_alter_audioasset_codec_and_more.py`
- `apps/audio/models.py`
- `apps/audio/services.py`
- `apps/audio/signals.py`
- `apps/audio/storage.py`
- `apps/audio/upload_views.py`
- `apps/audio/uploads.py`
- `apps/audio/urls.py`
- `apps/audio/views.py`
- `compose.yaml`
- `deploy/MOBY-LICENSE`
- `deploy/README.md`
- `deploy/media-worker-seccomp.json`
- `deploy/nginx.conf.example`
- `docs/API_SPECIFICATION.md`
- `docs/AUDIO_ARCHITECTURE.md`
- `docs/AUDIO_PROCESSING.md`
- `docs/AUDIO_STREAMING.md`
- `docs/AUDIO_UPLOADS.md`
- `docs/DATABASE_DESIGN.md`
- `docs/DEVELOPMENT.md`
- `docs/MILESTONE_4_REPORT.md`
- `docs/SECURITY_AND_RELIABILITY.md`
- `nocta/settings/base.py`
- `nocta/settings/test.py`
- `scripts/verify_decoder_runtime.py`
- `scripts/verify_media_http.py`
- `tests/test_audio_migrations.py`
- `tests/test_audio_pipeline.py`
- `tests/test_edge_cases.py`

## CI follow-up

The first GitHub run reported40failures/233passes, with media remaining queued and
playback/waveform assertions consequently returning404. This is consistent with
decoder infrastructure failures, rather than independent range/auth regressions;
the supplied excerpt did not include the underlying Bubblewrap stderr. The native
Ubuntu24.04 package combination separately passed all273tests in a container.
CI now runs pytest in a dedicated image stage with the worker's tested security
policy instead of depending on the host runner's unprivileged namespace policy.
A real decoder preflight fails early if isolation is unavailable. The CI stage
adds system python3-minimal for the filesystem/environment/network isolation test;
the default production stage and application behavior remain unchanged. The
complete suite is retained, with no skips or assertion changes. Remote check
status must still be confirmed by GitHub after the follow-up push.

Follow-up validation: the CI-stage container's real decoder preflight passed and
pytest completed273passed,0failed,0skipped in56.36seconds with read-only root,
cap-drop ALL, no-new-privileges and the scoped seccomp profile. Ruff, formatting,
workflow YAML parsing and git diff whitespace checks also passed.

### AppArmor failure identified from the subsequent CI log

The diagnostic run reported `bwrap: Failed to make / slave: Permission denied`
before pytest. Docker's default AppArmor template explicitly denies mount,
independently of seccomp. The earlier local environment has no AppArmor security
option, explaining why its passing container tests did not establish runner
compatibility. CI is pinned to Ubuntu24.04 and now loads/selects a dedicated
AppArmor profile derived from the Moby default, preserving proc/sys denials and
signal/ptrace confinement while permitting Bubblewrap's namespace/mount setup.
All prior container restrictions and the real fail-closed preflight remain.
This is a runner policy correction, not an application/test assertion change.
Remote execution is required to confirm enforcement on GitHub's AppArmor host.
The profile compiled successfully with Ubuntu24.04's AppArmor parser using
`apparmor_parser -Q -K` (no host policy load). Workflow YAML parsing and whitespace
checks passed. The complete273-test pass from the prior container run remains
application regression evidence; it is not claimed as AppArmor enforcement proof.
