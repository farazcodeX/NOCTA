# NOCTA frontend

React foundation for the approved NOCTA Web and iPhone-inspired responsive web designs. This is Frontend Milestone 1: design system, shell, routing and transport foundations. Discovery, search, sign-in, upload, social and audio playback are not implemented here.

## Run locally

Use Node 24 LTS (minimum 24.15) and npm 11.9.0. From the repository:

```sh
cd frontend
npm ci
npm run dev
```

Open <http://localhost:5173>. The shell runs independently of Django and makes no API requests. `VITE_API_ORIGIN` is optional: an empty value uses the frontend origin. For future local API work copy `.env.example` to `.env.local` and set `VITE_API_ORIGIN=http://127.0.0.1:8000`. All `VITE_` values are public build configuration. Never put secrets or JWTs there.

Production API origins require HTTPS; HTTP is limited to loopback development/preview. The origin must have no path, credentials, query or fragment. The backend paths already include `/api/v1/`. Production hosting must serve `index.html` for client-side routes and proxy `/api/v1/` to the backend or configure the exact backend CORS origin. This milestone does not change backend CORS, Nginx or deployment behavior.

```sh
npm run build
npm run preview
```

Open <http://localhost:4173>. Vite's preview server is for local build review, not production hosting.

## Design review

Development-only destinations:

- `/design-preview`: approved desktop and iPhone Home sample composition, with an explicit preview notice. No audio or sample API responses.
- `/design-system`: reusable components, keyboard interactions, all three overlays, feedback and glass fallback controls.

Both routes, their fixture data and geometric sample SVGs are excluded from the production JavaScript build. The live `/` shell uses honest unavailable/empty states and never presents the design samples as real catalog content. Future navigation remains visibly unavailable, with accessible explanations; no fake feature pages are registered.

The ten source PNGs are retained in [docs/design-reference](docs/design-reference), with original filenames and SHA-256 hashes in its manifest. See [design decisions](docs/DESIGN.md), [architecture](docs/ARCHITECTURE.md) and the [milestone report](docs/MILESTONE_1_REPORT.md).

## Verification

```sh
npm run check
npx playwright install chromium
npm run test:e2e
```

`check` runs TypeScript, ESLint, Prettier, component/routing/API tests, generated-schema drift checking and the production build. Browser tests start both dev and production-preview servers; run `npm run build` before browser tests. For a preinstalled browser: `CHROMIUM_EXECUTABLE_PATH=/usr/bin/chromium npm run test:e2e`. Browser coverage includes five viewport sizes, keyboard focus, overlays, enlarged text, accessibility scans, motion/contrast fallbacks, no accidental API requests, and production exclusion of development routes. Screenshots are saved in `docs/verification/`; Playwright traces and its HTML report are ignored by Git.

Regenerate API types after approved backend schema changes:

```sh
npm run api:generate
npm run api:check
```

Commit `package-lock.json` and use `npm ci`; dependencies have exact versions. TypeScript 5.9.3 satisfies the OpenAPI generator's supported `^5.x` peer range. No state library or large UI framework is needed; local component state, an in-memory session store and TanStack Query cover the foundation.
