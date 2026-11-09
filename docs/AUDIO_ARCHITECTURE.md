# Audio lifecycle and delivery

Status: design specification. Existing implementation references: `apps/audio/{services,views,authentication,signals}.py`, worker/cleanup commands and `deploy/nginx.conf.example`. Proposed changes below are not implemented by this milestone.

## Ownership of responsibilities

Django owns identity, permission checks, quota reservation and lifecycle metadata. PostgreSQL owns relations, constraints, durable job claims and audit metadata. A separate worker probes/decodes/transcodes untrusted media. Storage owns private bytes and integrity checks. Nginx or authorized object/CDN delivery owns bulk transfer, Range and HEAD. No production design should hold a Gunicorn worker for the duration of a large stream.

## Initial upload contract

1. A verified active owner creates a private draft Track. `POST /api/v1/tracks/{id}/audio/` accepts one multipart `file`; original name is never a path. Only the owner uploads. API and ingress enforce bounded bodies and timeouts.
2. Current service copies chunks to a random `originals/<uuid>` under private MEDIA_ROOT, rejecting empty files and originals >104857600 bytes (100 MiB). It probes before the transaction, then reserves quota and writes AudioAsset+ProcessingJob atomically. On error it removes the copied original. This synchronous probe is existing behavior, not the desired final isolation boundary.
3. Proposed hardening: reject over-limit declared lengths early, but count actual bytes regardless; spool to a quarantine volume. Reserve capacity before expensive decoding with a staged upload state. Run probing in an isolated worker with no network and strict resources. Metadata state remains `queued` until input validates. Abandoned staging uploads expire and release reservation.
4. Defaults: max duration 3600 s; sample rate 8000–384000 Hz; one audio stream; reject actual video streams while allowing attached cover art. Supported input families: MP3, WAV PCM, FLAC, AAC/M4A (audio in MOV/MP4 containers), Ogg Vorbis/Opus. Container **and** codec allowlists must pass FFprobe; extension and client MIME are hints only. Reject playlists, remote URLs, archives, corrupt/truncated media, unsupported codecs and nonfinite duration. Artwork uses separate JPEG/PNG/WebP policy (5 MiB, 16 million pixels).
5. Current per-account reservation: `original_bytes + ceil(duration_seconds * 16000) + 1048576` against default 1073741824-byte quota. The 16000 bytes/s estimates 128 kbit/s MP3; 1 MiB is overhead allowance. Lock the account and recheck active/verified/track state before commit. The response is 202 with asset state; it does not promise playable audio.

FFmpeg's documented `-fs` cap may overshoot slightly. Therefore the formula is not a hard actual-byte guarantee. Proposed acceptance: measure output+waveform size after processing, compare against reservation, then reconcile or fail safely under the account lock before ready. Current used_bytes is reserved bytes and may overestimate; expose that semantic, do not call it actual usage.

## Processing state machine

```mermaid
stateDiagram-v2
    [*] --> queued: validated upload + job commit
    queued --> processing: short claim transaction
    processing --> ready: validated outputs + fenced metadata commit
    processing --> queued: retryable failure / lease expires
    processing --> failed: three attempts exhausted or permanent failure
    failed --> queued: explicit operator retry proposed
    ready --> [*]: delete / replace via cleanup
```

Existing claims use `select_for_update(skip_locked=True)`, attempt count, a 15-minute lease and random lease token. Work executes outside the claim transaction. Current transcode timeout is 480 s, waveform timeout 120 s; reclaim remains possible after a crash. Completion must compare lease token and current state; a stale worker may delete only its own attempt outputs, never another worker's rendition. This is **at-least-once execution with fenced publication**, not exactly once. Add bounded exponential backoff with jitter (`available_at`), failure classification and explicit retry permission later; current retries are immediately queued and have three-attempt maximum.

Processing steps:

1. Revalidate input from private storage and record duration, codec, sample rate, source bytes and proposed checksum. Never trust request metadata.
2. Transcode first audio stream to a versioned MP3 derivative: stereo, 44.1 kHz, 128 kbit/s, strip metadata and video, one encoding thread initially. The current worker uses FFmpeg and re-probes duration with tolerance `max(1 s, 2%)`; a successful subprocess exit is insufficient by itself.
3. Decode derivative to mono 8 kHz signed 16-bit PCM and aggregate absolute maxima into <=1000 normalized peaks [0,1]. Return duration+peaks to authorized clients. Existing implementation captures all PCM in memory (up to roughly 57.6 MB at one hour before Python overhead); proposed streaming peak accumulation must bound memory. Strip unwanted tags before delivery.
4. Write a unique temporary output; atomically rename on local filesystem; validate checksum, bytes, duration and accounting. Under current lease token, mark asset ready and job done together. For object storage, upload immutable outputs and verify before publishing their keys; there is no atomic filesystem rename in an object store.
5. On failure, remove attempt temp files, persist a safe failure code and retry or fail terminally. On process death, lease recovery and an orphan sweeper handle uncommitted files. Preserve original for approved retry until retention policy says otherwise.

Isolation target: non-root worker, no outbound network, restrictive protocol/demuxer allowlists, read-only application filesystem, writable bounded scratch volume, 1 CPU and 512 MiB initial container limit, per-process timeout and open-file/process limits. Benchmark the longest accepted input before promising those limits. FFmpeg options are defense in depth, not a sandbox. Keep decoder packages patched.

## Streaming and private access

`GET/HEAD /api/v1/tracks/{id}/stream/` first evaluates track visibility, owner status, takedown and ready asset. A valid session grants only policy-authorized access. A 60-second signed, track/user/token-version-scoped playback ticket accommodates media clients that cannot attach Authorization; issuance requires authenticated access and replay is possible during TTL. It is not DRM. A ticket is revalidated on each new stream request, including account status. Ticket query strings must be redacted everywhere.

Development can serve bytes from Django. Production initially uses `NOCTA_DELIVERY=nginx`: Django returns `X-Accel-Redirect` to an `internal` location backed by the private volume. No public `/media/` route or original download URL. Verify that direct `/_protected/` access fails and authorization headers/tickets never reach public logs.

Byte-range contract: advertise `Accept-Ranges: bytes`; full GET 200, single satisfiable Range 206 with correct `Content-Range` and `Content-Length`; invalid/unsatisfiable range 416 with `Content-Range: bytes */size`. Support closed, open-ended and suffix ranges; current local implementation rejects multiple ranges. HEAD returns headers without body; a mismatched If-Range causes full 200. Missing ready bytes returns 503 without revealing paths. Nginx may implement different standards-permitted multi-range behavior; add integration tests rather than assuming identical edge semantics. Use representation-version ETags for future replacements; the present ETag is asset UUID.

Privacy changes affect the next request; bytes already delivered or an ongoing authorized connection cannot be recalled. Private responses use `Cache-Control: private, no-store`. Public immutable caching is a later optimization requiring invalidation and moderation SLA design. Waveforms and artwork use the same policy as the parent; seemingly harmless metadata can leak private tracks.

## Storage selection and growth

| Choice | Suitability | Trade-off |
|---|---|---|
| Durable local volume + Nginx | Recommended initial single-host development/limited release; matches code | Simple, but backups, capacity, host failure and multi-host sharing are operator responsibilities |
| AWS S3 private buckets | Recommended managed object-storage target when region/legal access permit; broad ecosystem and integration options | Storage/request/egress budget and provider access need review; no current NOCTA adapter |
| Cloudflare R2 | Strong alternative for delivery-heavy traffic, subject to region/legal/access checks | S3 compatibility is a subset; presigned URLs use S3 API hostname and do not work on custom domains; custom-domain CDN authorization is a separate design |
| Self-hosted S3-compatible storage (e.g. MinIO) | Local compatibility testing or an explicit self-hosting constraint | Adds storage operations, redundancy, upgrades and license review; not an automatic simplification |

Use private buckets/prefixes for originals, playback and artwork; block anonymous origin access. Keep opaque storage keys and provider metadata out of API responses. Scope credentials per worker/API role and operation; worker reads originals/writes derivatives, delivery reads only selected derivatives. Version rendition keys and store checksum/byte count in metadata. Database pointers and bucket inventory must reconcile; backups of metadata alone cannot recover music.

Future direct upload flow (not implemented): initiate UploadSession with expected size, checksum and idempotency key; reserve quota; return expiring scoped PUT or multipart-upload authorization to quarantine; complete verifies object size/checksum and session ownership, transitions once to queued; abort/expiry deletes staged object and releases reservation. Never publish directly from client completion and never trust MIME/ETag as universal content hashes. Provider multipart uploads differ from HTML multipart-form POST; verify each provider operation.

CDN target: Django grants short-lived access after policy checks; use private origin and edge-validated signatures or an authenticated gateway. A 60-second object URL bounds new-request exposure but cannot revoke bytes already delivered. Do not cache bearer-authorized responses under a shared key. Before replacing per-request application checks, agree a revocation SLA and test takedown/private/suspension transitions, Range, expiry during seek and origin bypass. HLS/multiple bitrates are later requirements, not initial dependencies.

## Cleanup and evidence

Schedule `cleanup_media`, expose backlog age, and add staging/orphan reconciliation. Deletion must survive DB/storage partial failure and be idempotent. Retention proposal: abandoned uploads 24 h; failed attempts 7 days pending policy; originals retained while track active unless explicit product policy changes. These are proposals, not configured jobs.

Required later tests: supported-format fixtures; corrupt/polyglot/oversize inputs; simultaneous reservations; kill worker after output before commit; lease reclaim and stale completion; disk full; actual output over reservation; delete during processing; single/suffix/open-ended ranges; private CDN bypass; backup restore and garbage replay. Existing smoke covers registration→verification→upload→worker→waveform→Range→private access→deletion, but does not prove production Nginx/object/CDN behavior.
