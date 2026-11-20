# NOCTA frontend

NOCTA is a music discovery and social platform with a Django/DRF/PostgreSQL
backend and a responsive React web frontend. This application uses **JavaScript
and JSX**, Vite, React Router, TanStack Query and the existing NOCTA design tokens.
It is not a native iOS application.

## Implemented

- **M1:** responsive desktop/mobile shells, reusable components and design system.
- **M2:** registration, username sign-in, verification/resend, password recovery,
  reset, memory-only sessions, serialized refresh rotation and protected `/account`.
- **M3:** public Home discovery, `/discover` filtering, taxonomy, artists, playlists,
  and `/search` with categories, sorting, 300ms debounce, URL state and pagination.
- **M3.1:** additive artist identities, search images, accurate Browse pagination
  schema and mandatory real-backend integration jobs in the frontend workflow.

- **M4–M5:** track details, comments, reposts, single persistent player and queue.
- **M6–M8:** personal library, playlist editing, following, profiles and notifications.
- **M9:** Account → Creator Studio: private drafts, owned tracks, metadata/artwork,
  real multipart transfer, secured processing, replacement, publication and deletion.
- **M10:** Account → Safety Center for contextual reporting, owned report history,
  restrictions and appeals. Sign-in also offers restricted review access.

Public discovery is not personalized: no personalized recommendation endpoint exists.

## Development

Requirements: Node 24 LTS **24.15+**, npm **11.9.0**; Python 3.12/3.13 and local
PostgreSQL 17 for Django/integration tests. See the root README for `uv sync --frozen`,
private local environment initialization, PostgreSQL and backend bootstrap.

```sh
cd frontend
npm ci
npm run dev
```

Vite serves port 5173 and proxies `/api` to Django on `127.0.0.1:8000`, retaining
the frontend Host so generated pagination links remain on the trusted origin.
Without Django, catalog pages show unavailable states; the shell still renders.

For a separate API origin, copy `.env.example` to ignored `.env.local` and configure
`VITE_API_ORIGIN` with an **origin only**, without `/api/v1/`, credentials, query or
fragment. Restart Vite after changes. HTTPS is required except for loopback-to-loopback
local development. Separate origins require exact backend CORS configuration.
Production hosting needs SPA fallback, HTTPS and an API reverse proxy or explicit
API origin/CORS. The development proxy is not production hosting.

Tokens remain an atomic **in-memory** pair: reload signs out. No access/refresh
credentials belong in browser storage, cookies, URLs or build-time configuration.
The backend uses bearer JSON tokens, not JWT HttpOnly cookies; ordinary API calls
omit cookies and do not use Django Admin's session/CSRF flow.

## Architecture

- `src/application`: providers and shared Query policies.
- `src/routes`, `src/layouts`: routing, protected account and responsive shells.
- `src/authentication`: the existing memory store and serialized auth client.
- `src/services`: trusted-origin fetch transport and schema-derived operation catalog.
- `src/features/discovery`: collection queries, safe pagination, search and taxonomy.
- `src/components`, `src/styles`, `src/design-system`: reusable UI and tokens.

Track `artists` remains the writable UUID list; read-only `artist_details` supplies
names and nullable avatar URLs without a separate artist-page lookup. Search's
nullable `image_url` points to the existing protected artwork/avatar routes.
See [API mapping](docs/M3_API_MAPPING.md) and [architecture](docs/ARCHITECTURE.md).

## Checks

Run from `frontend/`:

```sh
npm run check
CHROMIUM_EXECUTABLE_PATH=/usr/bin/chromium npm run test:e2e
CHROMIUM_EXECUTABLE_PATH=/usr/bin/chromium node scripts/test-auth-backend.mjs
CHROMIUM_EXECUTABLE_PATH=/usr/bin/chromium node scripts/test-discovery-backend.mjs
CHROMIUM_EXECUTABLE_PATH=/usr/bin/chromium node scripts/test-track-backend.mjs
npm run build
npm run preview
```

`check` runs source-language validation, lint, formatting, contract drift, Vitest and
production bundling. Build before browser tests: Playwright starts dev and preview
servers on ports 5173/4173. Both ports must be free for integration suites. If no
system browser exists, use `npx playwright install chromium` and omit the executable
variable. Preview uses port 4173; it needs production-style API configuration.

The shell browser suite uses controlled empty API fixtures. The real runners
use actual browser requests through Vite to Django, with no API-response forwarding
interceptor. They reuse one lifecycle helper and root `scripts/frontend_integration.py`:

- Migrate a uniquely named disposable PostgreSQL database using the configured local
  role, which needs create/drop database permission; never use production credentials.
- Use temporary private media/mail directories; no real email is sent.
- Auth exercises registration, verification, real access expiry/refresh rotation,
  rejected refresh reuse, logout, protection, recovery and reset. Its shortened
  access lifetime and faster password hasher are process-local test settings.
- Discovery seeds controlled catalog metadata and real stored images rasterized
  from existing approved SVG assets. It covers categories, filters, pagination,
  identity/image contracts and responsive accessibility. Loading/error scenarios
  deliberately delay or fail requests, then resume actual backend responses.
- Track detail covers authenticated/private metadata, comment creation and paging,
  canonical millisecond timestamps, idempotency, repost state, real images and
  mobile accessibility. It does not exercise playback.
- Stop the owned server and drop the database on completion. Fixtures never enter
  production bundles. Audio metadata is a fixture; no processing/streaming is tested.

The frontend workflow separates static/unit/build and shell checks from mandatory
`auth`, `discovery` and `track` integration jobs, plus `playback`, each with ephemeral PostgreSQL 17. Missing
prerequisites and failing integration tests fail CI. Workflow configuration is not
proof of a successful hosted run; inspect its actual results.

## Contract and visual evidence

Regenerate API artifacts from their sources, never by editing generated output:

```sh
# repository root
uv run python scripts/export_openapi.py
uv run python scripts/export_api_reference.py
# frontend/
npm run contract:update
npm run contract:check
```

Development-only `/design-review` and `/style-guide` remain sample/reference views
and are excluded from the production bundle. They are not API-backed product data.
Original design exports under `design/originals/` remain unchanged.

See [screenshot provenance and capture command](docs/screenshots/README.md) for the
committed API-backed M3 evidence. Routine shell tests write fixtures to test results
and do not overwrite committed screenshots.

## Track detail (M4)

Real track references open `/track/:trackId`, with actual artist/artwork metadata,
paginated timestamped comments, and authenticated repost controls. Read the
[API and design decisions](docs/M4_TRACK_DETAIL.md) for permissions, privacy,
materials, accessibility and reference inventory. Playback remains M5.

## M5 audio playback

A single shared audio element now supports public and authorized private playback,
play/pause, seeking, volume/mute, previous/next, repeat/shuffle, waveform and comment
seeking, queue editing and supported Media Session controls. Queue IDs and volume
are the only persisted playback preferences; logout clears playback and queue.
Playback tickets remain memory-only media sources. Likes, uploads, playlist editing
and other later milestones remain unavailable. See [M5 API mapping](docs/M5_API_MAPPING.md)
and [M5 report](docs/M5_REPORT.md) for validation and limitations.

With the existing local PostgreSQL setup and Chromium, build then run:

```sh
npm run check
CHROMIUM_EXECUTABLE_PATH=/usr/bin/chromium node scripts/test-playback-backend.mjs
```

The playback integration job is included in the frontend CI matrix. It uses actual
Django responses and synthetic MP3 bytes, checks HTTP Range, private tickets,
short-lived ticket renewal, logout cleanup and responsive accessibility.

## M6 personal library and playlists

`/library` requires sign-in and shows owned playlists and liked tracks.
`/playlists/:playlistId` follows backend visibility, with item controls for
owner/editor and metadata/deletion controls for the owner. Track detail includes
Like/Unlike and Add to playlist. Existing M5 playback is reused.
See [M6 API mapping](docs/M6_API_MAPPING.md), [design audit](docs/M6_DESIGN_AUDIT.md)
and [report](docs/M6_REPORT.md). Run the isolated library browser journey with
`CHROMIUM_EXECUTABLE_PATH=/usr/bin/chromium node scripts/test-library-backend.mjs`.

## M7 profiles and following

`/profiles/:username` presents public user identity, separate Uploads/Credits,
Followers/Following and real Activity sections. Artists are eligible public users,
not a new account type. Discovery, profile/artist search, track credits and comment
authors link to profiles. Account links to your public profile and protected
`/feed`, which shows backend-filtered activity from followed accounts plus self.
All music uses the existing M5/M6 player, likes and playlists.
See [capability audit](docs/M7_CAPABILITY_AUDIT.md),
[design audit](docs/M7_DESIGN_AUDIT.md), [API mapping](docs/M7_API_MAPPING.md) and
[report](docs/M7_REPORT.md). Run the real social suite with
`CHROMIUM_EXECUTABLE_PATH=/usr/bin/chromium node scripts/test-social-backend.mjs`.

## Creator Studio integration

```sh
node scripts/test-creator-studio-backend.mjs
```

Requires Docker and Chrome (`CHROMIUM_EXECUTABLE_PATH` when using a system binary).
The runner builds the locked CI image, creates its own PostgreSQL container and
private media volume, and runs the real API and worker as the image's nonroot user.
It preserves read-only root, capability drop, no-new-privileges, seccomp and worker
resource bounds. Set `NOCTA_APPARMOR_PROFILE=nocta-media-ci` on a host that has
loaded `deploy/media-ci.apparmor`; hosted CI loads and verifies that exact profile.
Creator tests use frontend port 5179 and API port 8009, with separate generated
reports. Optional Playwright filters can follow the runner command (`--grep`).
The runner removes only its own containers/volumes on exit. No decoder bypass is
supported. See `docs/M9_REPORT.md` for behavior and verification limits.

## Safety Center integration

Run `node scripts/test-safety-center-backend.mjs` from the frontend directory
with Chromium and the local PostgreSQL configuration used by the other real
integration suites. It exercises real reports, restrictions, appeals and
restricted credentials. See [M10 report](docs/M10_REPORT.md).

## Staff Moderation Console

Authorized operators use `/staff` with ordinary sign-in and a provisioned
TOTP device. The console provides case review, enforcement, restoration,
copyright review, appeal decisions and read-only audit. The backend remains
the authority for staff access and operations. Run
`node scripts/test-staff-console-backend.mjs` from frontend for the disposable
PostgreSQL integration suite. [M11 report](docs/M11_REPORT.md)
