# M15 playback reliability audit

## Baseline and reproduction

Audited M14 `3cb93d4d8bdbeb0c6647be77ee49c963abc187c5`. The default media
ticket lifetime is 60 seconds (bounded deployment setting
`NOCTA_PLAYBACK_TTL`, 5–120 seconds). The M14 player called the full
track-start path after `TTL - min(10 seconds, TTL / 5)`, once after
50 seconds at defaults. That path paused audio, fetched metadata, requested a
new ticket and reset the source. A failed renewal, including 429, removed the
active source immediately. Normal prefetched media was interrupted by renewal
even if the browser could continue consuming the existing response.

The PostgreSQL regression `test_legacy_start_requests_exhaust_account_budget`
was run against an archive of that exact commit. It sends an authenticated
empty-body ticket POST every 50 seconds using controlled DRF and Django signing
clocks. Thirty starts succeeded and the 31st returned 429 at simulated elapsed
time 1,500 seconds. A second JWT session and different request IP for the same
account also returned 429. No process slept through a simulated long session.
This confirms the default interaction locally, independent of whether any
particular deployed browser or account has encountered it.

`apps/audio/views.py` uses DRF `ScopedRateThrottle`, scope `playback_ticket`.
The authenticated cache key uses the user primary key, so tracks, tabs, JWT
sessions and IP changes share the same budget. The default is 30/hour and
deployment may configure `NOCTA_RATE_PLAYBACK_TICKET`. Production uses Django's
database cache. DRF's cache update is best effort under concurrent requests.
The media scope is separate and defaults to 2,000/hour.

## Authorization, expiry and the media boundary

The ticket POST needs a JWT and live account session. `playable` applies the
current track visibility, moderation and ready-asset checks. The signed ticket
binds the track, user, session, account token version and password fingerprint.
`apps/audio/authentication.py` validates these claims on every new GET or HEAD.
A cross-session bearer and ticket combination is rejected. Logout and policy
changes affect subsequent requests. Expiry or revocation does not abort bytes
already authorized and handed off. A later request with the expired ticket,
including a Range request, fails authorization.

`Stream.get` implements local GET and bounded single-range streaming. HEAD
ignores Range and returns no body. Invalid or unsatisfiable ranges return 416,
and mismatched If-Range falls back to the full representation. In production,
authorization and range validation precede internal X-Accel-Redirect to
Nginx. No CDN is present in the checked-in topology. Tests exercise local byte
slices, HEAD, If-Range, 416 and the Django-to-Nginx authorization boundary.
They do not revalidate a deployed Nginx instance or network.

## Corrections and limits

The same endpoint accepts optional JSON renewal proof, the previous signed
ticket. A current JWT and matching live authorization are still required.
The previous ticket can serve as proof for at most twice the media TTL,
including one TTL of grace for suspension or delayed recovery. That grace
does not authorize GET or HEAD. Empty-body starts still use the original
budget. The account-scoped renewal budget is
`ceil(3600 / (TTL - min(10, TTL / 5))) + 2` per hour, or 74/hour at defaults.
It covers one continuous player at the supported cadence with two extra
requests for jitter. Repeated proof submission remains limited. DRF throttles
are not an atomic quota for simultaneous workers, and multiple tabs can
still exhaust an account's shared budget.

The React player keeps one warm ticket in memory while the active audio
source remains healthy. The original source is not reset just because a new
ticket arrived. If a seek, resume or media error needs an expired source
replaced, the player applies the valid warm ticket or fetches one and restores
position and play intent. Very old proof after suspension requires a bounded
new start. Visibility reconciliation and user actions share one in-flight
renewal per player. Track changes, logout and teardown abort obsolete work.
A transient warm-up failure leaves the current source intact and can retry
once, honoring Retry-After. Explicit authorization denial stops playback.
Once recovery needs new bytes, a failed recovery is surfaced through the
existing retry control. The app cannot guarantee gapless recovery when the
browser needs to reopen a source, or interrupt already authorized buffers.

No visual assets or styles changed. The tracked design language and the Apple
Design Skill's mirrored playing-audio guidance informed continuity and respect
for pause intent. Direct Apple HIG, Liquid Glass Gallery and MotionSites
requests returned proxy HTTP 403. The reference image archive was not needed
for this behavior-only change.

## Local verification

The M14 archive reproduction passed. M15 passed eight focused PostgreSQL
tests, eleven player component tests and nine Django-backed Chromium playback
tests. The real browser asserted that a renewal POST carries proof and keeps
the active audio URL while audio continues. The backend checked concurrent
same-session proof, bounded start and renewal scopes, expired and revoked
tickets, streaming across expiry and Nginx handoff rejection for invalid
requests. Lint, formatting, migration drift, strict OpenAPI exports, frontend
operation contract and production build passed. No full backend suite, image
build or hosted CI ran.
