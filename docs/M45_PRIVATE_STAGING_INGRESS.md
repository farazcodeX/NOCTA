# M45 — Private staging ingress

**Ingress implemented and tested. Complete staging release journey blocked.**

The previous TLS server ended with a catch-all HTTP 404. The ingress had
no React build mount, so the root and deep links stopped at Nginx.
`NOCTA_FRONTEND_DIR` now mounts the matching Vite build read-only.
Nginx serves the application shell for navigation, serves the asset
namespace directly, and returns 404 for absent assets. Django still handles
API and admin; Django static and both internal media locations retain their
own rules. The proxy preserves the request authority, including a nondefault
HTTPS port, and derives forwarded TLS and client-address headers from the
connection. Staging uses loopback HTTPS and the existing TLS-only policy.

## Verification

| Area | Status | Evidence |
| --- | --- | --- |
| Production frontend and local ingress | Passed | Vite build, Compose rendering, `nginx -t`, effective configuration and upstream, certificate-validated HTTPS responses for root and deep links, JS/CSS MIME types, readiness and real API search, anonymous 401, missing asset and API 404, protected paths, and admin CSRF cookie attributes. Plain HTTP on the TLS listener returned 400. Django runtime checks covered Secure/HttpOnly session settings. The frontend uses system fonts and emits no font files. |
| Database and backend regression | Passed | The digest-pinned staging PostgreSQL reported 17.11. The drill applied the release bootstrap with the dedicated migration role and validated the runtime database role. A separate disposable suite passed 181 focused auth, track, playlist and email tests. |
| Frontend regression | Passed | 38 focused component tests, source/lint validation and the 139-operation contract. |
| Chromium staging | Passed | Desktop 1440 px and mobile 375 px opened and refreshed the built Search route over trusted TLS. Both rendered real API results without unexpected console errors, failed asset requests or horizontal overflow. A third test exercised staged account and Creator Studio navigation. |
| Studio and playlists | Partial | Fresh WAV upload reached Queued through Studio. PostgreSQL held a queued job and version, and the private source file matched the recorded size and SHA-256. An owner-created private playlist persisted through the real API. Adding the processed upload, moving it and removing it await the confined worker. M44.1 remains covered by the focused component regression. |
| Account isolation | Passed within tested staging scope | A distinct signed-in account received HTTP 404 for the first account's private draft and playlist reads and edits and the draft stream. Anonymous reads also returned 404. Private playback tickets for ready media were exercised in the separate playback suite. |
| Registration and email | Partial | Staging returned HTTP 201 for registration and 202 for the verification request, and the pending email delivery was confirmed in PostgreSQL. Verification and reset completed with the real account delivery service and its configured file mailbox in the separate six-test Chromium auth suite. Production staging SMTP requires a controlled sender, trusted server and scoped egress. |
| Playback and seeking | Partial | Two separate real-backend Chromium regressions passed for HTTP 206 seeking and private playback tickets using prepared media. Fresh worker output and its playback through staging TLS remain blocked. |
| AppArmor and worker | Blocked | `deployment_preflight.py --apparmor-only` reported both `nocta-media-worker` and `nocta-media-decoder` unavailable. The staging drill started web and ingress with the worker stopped. Worker startup, ready and rejected processing, and effective host resource enforcement remain open. |

The initial staging browser harness used a trust database that Chromium
ignored when a legacy user trust database existed. The drill now gives the
browser an isolated trust store for the generated certificate. The separate
auth browser regression scopes success feedback to its text because the
application also has a global status region.

## Reproduce

See the [private staging commands](PRODUCTION_DEPLOYMENT.md#loopback-only-private-staging-drill)
and [release gates](M45_RELEASE_READINESS.md). The drill prints its ephemeral
HTTPS origin, runs its checks, then tears down its fixture project.

Focused regression commands, with a disposable PostgreSQL connection for
backend/browser integration:

```bash
python scripts/validate_deployment_files.py
python scripts/deployment_preflight.py --apparmor-only
pytest -q tests/test_auth_accounts.py tests/test_tracks_playlists.py \
  tests/test_account_email_delivery.py tests/test_email_release_integration.py
```

From `frontend/`:

```bash
npm run validate
npm run contract:check
npm test -- src/features/library/PlaylistDetail.test.jsx \
  src/features/library/PlaylistTrackPicker.test.jsx \
  src/features/discovery/discovery.test.jsx src/routes/routes.test.jsx
CHROMIUM_EXECUTABLE_PATH=/usr/bin/chromium node scripts/test-auth-backend.mjs
```

The two playback checks were selected from `tests/real-playback/playback.spec.js`
with the existing playback integration runner. They covered anonymous Range
playback and waveform seeking, plus session tickets, private authorization and
logout clearing the media and queue.
