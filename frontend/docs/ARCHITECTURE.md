# Frontend foundation architecture

`src/main.tsx` validates public configuration and mounts the provider/router tree. `app/` owns TanStack Query defaults and the registered routes. `layouts/` contains the responsive shell/navigation/player placement. `features/home/` holds the current empty home screen; `features/foundation/` is imported only in development for visual/component inspection. `shared/ui/` is presentational and contains no endpoint logic. `styles/` centralizes tokens, primitives, shell and preview layout. `assets/` contains development design samples. Tests are colocated for components/API/routes, with real-browser tests under `tests/`.

## Routes

Registered public routes: `/` and a real not-found fallback. Development-only `/design-preview` and `/design-system` are lazy-loaded. `app/route-inventory.ts` records planned public, auth, authenticated, account and overlay groups separately from registration. There are no empty feature routes, fake login redirects or stub discovery/search results. `auth/ProtectedRoute.tsx` prepares an authenticated outlet using an in-memory store and a clear signed-out boundary; it is tested in an isolated router, not exposed as a fake account feature. Presence of credentials is a UI condition, never a substitute for server authorization.

## Backend contract

Read `docs/REACT_INTEGRATION_GUIDE.md`, `FINAL_API_REFERENCE.md`, `FINAL_SYSTEM_ARCHITECTURE.md` and `openapi.json` in the parent repository. The schema contains 126 operations over 96 paths, OpenAPI 3.0.3. `openapi-typescript` generates `src/api/generated/schema.ts` directly from it. `api:check` compares a fresh in-memory generation, including the tool's standard header, to the committed artifact. `openapi-fetch` supplies typed methods, paths, path/query parameters, request bodies and response payloads.

`api/client.ts` provides one lazy client factory and a testable injected-fetch boundary. Requests use the configured trusted origin, full generated `/api/v1/` paths, `credentials: omit`, JSON Accept and a bearer header from memory. Unexpected off-origin requests and ticket URLs are rejected before credentials leave the browser. Per-request AbortSignal is supported by the transport. No production endpoint is called to populate the shell in M1.

`api/errors.ts` normalizes HTTP status, machine error code, safe human message, unknown field details, X-Request-ID and numeric/date Retry-After. Non-JSON ingress errors use generic copy, never proxy HTML. Error messages are rendered as React text. Successful 204 responses remain empty. Network and AbortError failures retain their native semantics. Pagination accepts only the trusted origin and `/api/v1/` prefix, preserving opaque cursor URLs. Types are compile-time guarantees; future feature adapters still need runtime handling appropriate to their data.

Query defaults: 30s stale time, 5-minute inactive cache, no focus refetch, at most one automatic retry for 500/502/503/504 without Retry-After, no automatic retry for auth/rate-limit errors, no mutation retries. Retry-After is exposed for future feature UX; requests with a server delay are not automatically retried early. A session replacement/clear cancels queries and clears the cache. This infrastructure does not persist protected data or infer availability/authorization from cache contents.

## Authentication boundary

The backend returns JSON access/refresh JWTs; no HttpOnly JWT cookie flow exists. The memory store atomically replaces the token pair and supports subscription/clear. It does not use localStorage/sessionStorage/cookies. Reload loses credentials. No sign-in UI, registration, token refresh orchestration, staff MFA, BFF or persistent login is implemented. A later auth milestone must serialize single-use refresh rotation and retry a request at most once, respecting absolute session expiry/revocation. No automatic refresh has been invented here.

## Audio boundary

Only the future player placement is present. No Audio element, fake time progression, playback queue, waveform simulation, media download, playback session completion or ticket renewal is implemented. Future work must resolve returned ticket URLs against the trusted API origin, retain tickets only in memory, preserve native Range/HEAD behavior, handle 200/206/416/If-Range, use no-store responses, and recheck live session/content authorization. No filesystem/CDN path may be synthesized from artwork or track identifiers.

## Dependencies and hosting

Six runtime packages: React, React DOM, React Router DOM, TanStack Query, Lucide React and openapi-fetch. No additional global state package or UI framework. Exact dependencies and npm lockfile make installs reproducible; npm 11.9 is the chosen package manager. Tooling uses Vite, TypeScript, ESLint, Prettier, Vitest/jsdom/Testing Library, Playwright/axe and the OpenAPI generator. See `package.json` for the complete inventory and exact versions.

No backend tracked file is modified by M1. A separate frontend CI workflow checks only the frontend and canonical schema changes, runs all frontend verification and uploads browser evidence. Existing backend CI remains intact. Static production hosting and its CSP/SPA rewrites are deployment work; do not serve Vite dev/preview in production or treat this milestone as release approval.
