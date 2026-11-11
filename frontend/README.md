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
