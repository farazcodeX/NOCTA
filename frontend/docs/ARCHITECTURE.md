# Clean JavaScript application structure

This implementation was written from a clean backend checkout. It is not a TypeScript conversion or a copy of the discarded application's components/configuration.

- `src/application`: React root, provider composition and QueryClient policy.
- `src/routes`: registered routes, error/not-found boundaries and tests.
- `src/layouts`: desktop rail, shell frame, mobile tabs and persistent player position.
- `src/components`: actions, SVG symbols, fields, media rows/cards, status/empty/error/loading/toast states, segmented tabs, action menu and one presentation foundation for modal/drawer/sheet.
- `src/design-system` and `src/styles`: semantic CSS variables, material/accessibility rules and responsive composition.
- `src/services`: plain-fetch transport, origin validation, normalized failures and JSON operation metadata.
- `src/authentication`: atomic memory-only credential pair and a protected-outlet boundary.
- `src/features`: live empty Home plus lazy, development-only visual review/style-guide modules.
- `src/hooks`: measured mobile tab height; `src/utils`: trusted cursor pagination handling.
- `src/assets`: newly redrawn geometric reference artwork, imported only by review modules.
- `tests`: DOM setup and real-browser verification; `scripts`: source-language audit and JSON contract synchronization.

## Routing

Production enables `/` and a real fallback. Future navigation entries are unavailable spans, with accessible descriptions and explicit future-state copy, rather than links to empty feature pages. Development adds `/design-review` and `/style-guide`. Their imports are behind Vite's development flag and disappear from production code, including sample music titles and reference artwork. No fake auth, account, upload, search, discovery, playlist or track feature pages are registered.

The protected outlet is prepared and tested in an isolated router; no nonexistent login endpoint/page is invented. Presence of an access token is only a UI condition; the backend remains authoritative for every request.

## Actual backend contract

The Milestone 8 integration guide, API reference and canonical OpenAPI were read. The source schema defines 126 operations over 96 paths. `scripts/api-contract.mjs` extracts operation identifiers, methods, path templates, parameters and security metadata into plain JSON, including a SHA-256 fingerprint of the canonical schema. `contract:check` detects drift. This is a runtime operation catalog, not generated TypeScript definitions or a new endpoint specification.

`makeApi` accepts an operation identifier from that catalog, encoded path parameters, allowlisted query keys, a JSON/FormData payload, AbortSignal and optional Idempotency-Key. Requests stay on the trusted API origin under `/api/v1/`, omit cookies and use an access bearer token from memory. Placeholder path parameters are required and encoded; unknown operations/query keys are refused. Multipart content boundaries are left to the browser. Empty 204 responses are preserved. The JSON client does not implement audio transport or media tickets.

Errors retain HTTP status, machine code, safe message, field details, X-Request-ID and numeric/HTTP-date Retry-After. Proxy HTML is never used as trusted UI content. Network/abort failures remain native exceptions. Pagination preserves opaque server cursors and checks the trusted API origin and prefix. Operation names/methods are checked at runtime; there is no static typing or full client-side schema validator. The backend validates domain input and authorizes access.

Query defaults use a 20-second stale window, 5-minute inactive cache, no focus refetch and at most one retry for transient 500/502/503/504 replies without a server Retry-After. Auth/permission/conflict/rate-limit failures and mutations are not automatically retried. Session changes cancel and clear cached work. The shell makes no API requests in this milestone.

## Authentication and media boundaries

Access/refresh tokens are replaced together in memory and never written to localStorage, sessionStorage, cookies or URLs. Reload loses them. No login, rotation, refresh races, revocation UI or persistent session flow is implemented. Later auth work must serialize the backend's single-use refresh rotation and respect absolute session expiry.

The player is a presentational placement foundation. There is no Audio element, advancing time, working queue, waveform simulation or stream completion credit. Future media work must use the actual short-lived ticket response, trusted URL resolution, native GET/HEAD/Range 200/206/416/If-Range behavior, private no-store handling and live session/content authorization. It must not synthesize public storage paths.

## Stack and deployment

Runtime dependencies are React, React DOM, React Router DOM and TanStack Query. No UI framework, icon package, external state library, typed client, TypeScript compiler or generator is used. ESLint 9 is pinned to the compatible peer range of the React JSX lint plugin; dependencies install without peer overrides. Vite handles JSX with the React plugin. `package-lock.json` and npm 11.9 provide reproducible installs. Ordinary library declaration metadata can exist in dependencies; it is not source or a TypeScript build step.

Static production hosting requires HTTPS, SPA fallback and an exact allowed API origin or same-origin reverse proxy. CSP and deployed CORS verification belong to deployment integration. Vite dev/preview are local tools. Existing Django code, migrations, schema, backend documentation and deployment files are untouched. A new standalone frontend workflow runs this application's validation and browser checks.

## Milestone 2 account access

The foundation boundaries above describe the pre-authentication milestone. Account
access is now registered under `/auth/*` with `/account` as a protected route.
`authentication/client.js` reuses `makeApi` for anonymous auth operations and for
protected requests with serialized refresh rotation. Credentials remain exclusively
in `session.js` memory. `useAccount` integrates server profile verification with
TanStack Query; `AccessBoundary` waits for that verification before rendering.
Login/logout clear cached account work; token rotation retains the same account.
Reload deliberately returns to an anonymous session. See the Milestone 2 report
for the complete supported flows, validation and security limits.

## Milestone 3 public collections

`features/discovery/data.js` owns public collection query keys, infinite paging,
URL search validation and result deduplication. Discovery calls reuse the M2
client's anonymous transport: public reads remain usable when signed out or when
an unrelated bearer session expires. The public endpoints apply the same visibility
policy to every visitor. Account changes still cancel and clear Query caches.

`Collection.jsx` reuses the existing CoverCard, TrackLine, ArtistTile and status
primitives. `Search.jsx` coordinates local input with shareable Router parameters,
300ms debounce, categories, track filters and ordering. Keys separate operation,
filters and page size; AbortSignals prevent stale queries from committing data.
Only the server's next page number is followed after validating origin and path;
filters and ordering remain the original request's values. Search result records
expose a nullable protected `image_url`. Tracks retain the
UUID `artists` write contract and add read-only `artist_details`; names and avatar
URLs come directly from these identities, not a separate artist-page lookup.

Home uses small initial collections with explicit incremental loading; Discover
and Search use 12-item pages. Existing Query freshness, retry and cache lifetimes
are retained. No global discovery store, playback implementation or dependency was
added. The Vite-only API proxy supports local development; deployment routing and
cross-origin CORS remain explicit infrastructure configuration.

## M3.1 contract and integration stabilization

The generated Browse contract now declares its runtime paginated Track envelope,
page/page_size and typed filters while retaining existing operation IDs. The fetch
transport needs no pagination exception. `nocta/media_urls.py` shares protected
artwork/avatar URL construction across Track/Profile/Playlist and search records;
image permissions remain in the existing backend views.

The existing real-auth and discovery commands share a process lifecycle helper and
root `scripts/frontend_integration.py`. Each uses test settings, a uniquely named
local PostgreSQL database, temporary media/mail and actual browser requests through
Vite. Explicit `changeOrigin: false` preserves pagination Host semantics. Process
cleanup drops the test database; no API-response forwarding interceptor is needed.
Request-delay/failure injection is limited to dedicated resilience scenarios.
Mandatory workflow jobs are configured separately from mocked shell tests; hosted
execution must be verified from the actual GitHub Actions results.

## M5 player

`PlayerProvider` is mounted once inside the application environment and owns one
HTML audio element across route changes. Its abort controller and generation
counter reject stale metadata, ticket and waveform responses. Session scope
changes stop and unload audio and clear the queue; credential refresh retains the
same scope. Local persistence is restricted to bounded queue UUIDs and volume.

Public streams use the trusted schema-derived URL. Signed-in streams use the
backend's session-bound ticket URL exclusively as the audio source. Tickets are
validated for exact origin/path/query and never copied into navigation, logs,
error text or storage. A timer refreshes a playing source before expiry while
restoring its position and playback intent. Paused playback obtains fresh tickets
when needed. Rate limits and unavailable resources fail closed with explicit
retry. The backend's 30/hour ticket limit can interrupt long continuous signed-in
sessions; changing server policy is outside this frontend milestone.

Queue edits, repeat, shuffle, waveform seeking, comment seeking and Media Session
controls share that owner. Native media delivery handles HTTP Range. Waveform
failure leaves ordinary seeking available. The player uses existing controls,
materials and tokens; new CSS is limited to feature controls. Real integration
fixtures generate an MP3 in a disposable private media directory, without changing
application backend behavior or weakening the production decoder.
