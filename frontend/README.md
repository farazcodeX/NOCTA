# NOCTA — React JavaScript foundation

A clean React.js + JavaScript + JSX rebuild from backend Milestone 8. This directory was created from scratch after removing the previous frontend branch; no previous frontend components, configuration or application architecture were copied.

## Start

Node 24 LTS, minimum 24.15; npm 11.9.0. From the repository root:

```sh
cd frontend
npm ci
npm run dev
```

Open <http://localhost:5173>. No backend service is required to render the shell. Discovery, sign-in, search, uploading, social features and playback belong to later milestones.

The real `/` route presents honest empty/unavailable states. Development-only visual destinations:

- `/design-review` shows the populated approved desktop/iPhone Home compositions with a visible sample notice. Sample music and geometric artwork never appear in the production application.
- `/style-guide` demonstrates reusable components, modal/drawer/sheet presentations and material/accessibility fallbacks.

The browser application remains responsive web, not native iOS. The linked Apple design principles inform web-safe controls, layout, focus and materials.

## Commands

```sh
npm run check
CHROMIUM_EXECUTABLE_PATH=/usr/bin/chromium npm run test:e2e
npm run build
npm run preview
```

`check` validates JavaScript-only sources and dependencies, plain-JS syntax, JSX/ESLint, formatting, the backend contract, Vitest and production bundling. Browser tests start both local servers, so build before running them. Without a system Chromium, use `npx playwright install chromium` and omit `CHROMIUM_EXECUTABLE_PATH`.

Preview serves the production build on <http://localhost:4173>. Vite dev/preview are local development tools, not production hosting.

## Backend configuration

`.env.example` contains public build-time configuration only. Copy it to `.env.local` when API integration is needed. `VITE_API_ORIGIN` is an origin, without `/api/v1/`, credentials, query or fragment. Empty uses the frontend origin. HTTPS is required except for loopback frontend-to-loopback backend development.

No secrets or JWTs belong in environment variables, URLs or storage. Access/refresh tokens are held as an atomic in-memory pair; reload loses them. The foundation does not implement login or refresh behavior. Future features must follow `../docs/REACT_INTEGRATION_GUIDE.md`.

The backend OpenAPI file produces a plain JSON operation catalog:

```sh
npm run contract:update
npm run contract:check
```

No TypeScript compiler, types generator, TypeScript syntax or configuration is used. Installed third-party libraries can ship their own declaration metadata; those files are not application sources or a TypeScript build requirement.

## Sources and handoff

- [Original PNGs and hash manifest](design/manifest.json)
- [Design specification and comparison](design/SPECIFICATION.md)
- [Architecture and integration boundary](docs/ARCHITECTURE.md)
- [Reset and rebuild report](docs/REBUILD_REPORT.md)
- [Actual browser screenshots](docs/screenshots)

Production static hosting needs SPA fallback handling, HTTPS and an appropriate exact API CORS origin or same-origin reverse proxy. This task does not change the completed backend or its deployment.

## Continuous integration

The Ubuntu 24.04 GitHub-hosted runner already supplies Google Chrome and its system
libraries. CI selects that executable through `CHROMIUM_EXECUTABLE_PATH` and runs the
full Playwright suite. It does not invoke `playwright install --with-deps`, which
previously stalled on Ubuntu mirror DNS failures. A missing browser fails the job;
browser tests are never skipped. Local machines without a browser can still use the
installation command documented above.

The feature branch includes a merge of `main` to reconcile PR #12. `main` had already
received the discarded TypeScript frontend through PR #11. The merge retains the
JavaScript rebuild and removes the superseded TypeScript tree and workflow; no
backend file or backend milestone branch is changed.

## Milestone 2: account access

`/auth/sign-in`, `/auth/register`, `/auth/verify`, `/auth/forgot-password` and
`/auth/reset-password` use the real Django API. `/account` verifies the current
session before rendering account details. Email verification and recovery accept
one-time tokens pasted from email; credentials are never put in URLs.

Configure `VITE_API_ORIGIN=http://127.0.0.1:8000` in ignored `.env.local` for a
local backend on a different port. Its development CORS configuration must allow
the exact frontend origin. Production requires HTTPS and an exact allowed origin,
or a same-origin reverse proxy for `/api/`. Restart Vite after changing environment
configuration. Tokens stay in memory: reload signs out, as the backend integration
guide requires. There is no HttpOnly-cookie/BFF flow in this backend.

Run `npm run check` and the existing browser suite as above. For the real backend
account lifecycle and responsive accessibility checks, first bootstrap the local
backend/PostgreSQL using the root README, then run from this directory:

```sh
CHROMIUM_EXECUTABLE_PATH=/usr/bin/chromium node scripts/test-auth-backend.mjs
```

This starts a temporary development Django process on port 8002, forwards test
browser API requests to its real endpoints, and delivers test email into a private
temporary directory. It removes that mailbox and stops its own server afterward.
It raises throttles only in that test process and creates unique test accounts in
the local development database. Never use production settings or data for this
command. No HTTP response is mocked in this suite. The ordinary Vitest suite uses
controlled response fixtures for refresh races and UI error/loading checks.

See [Milestone 2 engineering report](docs/MILESTONE_2_AUTHENTICATION.md) for scope,
security behavior, actual validation and outstanding design-reference access.

## Milestone 3: discovery and search

Home now reads public trending/recent/popular tracks, artists, playlists and genre
metadata. `/discover` supports track ordering and server-derived genre/tag/artist
filters. `/search` supports the backend's all/track/artist/profile/playlist types,
300ms debounced URL queries, track sorting and genre/tag filters, and Load more.
There is no personalized music recommendation endpoint: these are public catalog
views for both signed-in and anonymous visitors. Cards do not start playback or
link to unimplemented detail pages.

The Vite development server proxies `/api` to local Django on port 8000 while
preserving the frontend Host for pagination. The existing `VITE_API_ORIGIN` option
still supports a separate trusted API origin. Production and Vite preview need a
same-origin API reverse proxy or an explicit API origin with appropriate CORS;
the development proxy is not production infrastructure.

Run the regular check/browser commands above, plus the M2 real-auth runner to
verify authentication. For discovery against a disposable PostgreSQL database:

```sh
CHROMIUM_EXECUTABLE_PATH=/usr/bin/chromium node scripts/test-discovery-backend.mjs
```

This requires the existing Python `.venv`, reachable local PostgreSQL with
permission to create/drop test databases, and free port 8003. It migrates a uniquely
named test database, seeds controlled catalog metadata, starts the actual Django
API, runs eight browser tests, then stops its process and drops the database.
No production data or backend files are changed. Audio metadata is a test fixture;
this suite does not process or stream audio. One browser scenario injects a 503 to
exercise retry, then resumes real backend responses. Browser screenshots are
written under `/tmp`. The fixtures never enter the production bundle.

See [M3 API mapping](docs/M3_API_MAPPING.md) and the engineering report provided in
the milestone chat for the audited contract, validation and known limitations.
