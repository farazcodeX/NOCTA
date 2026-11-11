# NOCTA Frontend Milestone 1 — handoff

## Scope and Git baseline

Started on `feat/milestone-8-production-readiness` at exact commit `3bab5fd234cad72013300608038cddf5db861778`, with a clean working tree. Work is on `feat/frontend-m1-foundation`. No backend implementation, backend documentation, canonical schema, existing CI workflow or backend branch has been modified or merged. The milestone commit identifier is provided with the final delivery; this report lives inside that commit.

This implements the React foundation, design system, responsive application shell and integration boundaries. It deliberately stops before Frontend Milestone 2. No audio playback, catalog discovery, search service, authentication experience, upload flow, social functionality or native iOS app is represented as complete.

## Files and architecture

All application files are new under `frontend/`. The only new file outside it is `.github/workflows/frontend.yml`, an independent frontend check workflow. [FILES.txt](FILES.txt) enumerates the full delivery.

| Area          | Files / purpose                                                                                                                                                                                             |
| ------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Project       | package/lockfile, Vite, strict TypeScript, ESLint, Prettier, HTML entry, safe env template, ignore rules and README                                                                                         |
| App           | provider composition, QueryClient policy, router, real errors/fallback, planned route groups                                                                                                                |
| Layouts       | AppShell, desktop Sidebar/header, mobile navigation and player placement                                                                                                                                    |
| Features      | honest empty Home; development-only DesignPreview, DesignSystem, fixtures and preview shell                                                                                                                 |
| Shared UI     | buttons/icon buttons, inputs/search, navigation items, tabs, track/artwork/artist/playlist components, section headings, dropdown, tooltip, modal/drawer/sheet, toast, status, skeleton, empty/error states |
| API/auth      | generated schema, typed client, origin validation, error normalization, cancellation, trusted pagination, memory-only credential store and protected-outlet foundation                                      |
| Styles/assets | five CSS files with centralized tokens, base/accessibility rules, shared styles and responsive shell; six development-only sample SVGs and a small favicon                                                  |
| Verification  | unit/component/router tests, browser tests/config, actual screenshots, retained source PNGs/manifest, architecture/design/handoff docs                                                                      |

Presentational UI does not fetch data. Features compose it. API and auth live outside the component layer. No extra global state package or large UI framework was added.

## Dependency inventory

npm 11.9.0 and `package-lock.json` establish reproducible installs (`npm ci`). All direct package versions are exact. Tested with Node 24.22.1; the declared Node floor is 24.15 to meet the combined jsdom/tooling engine requirements. TypeScript 5.9.3 was selected because the generator supports `^5.x`.

Runtime packages: React 19.3.1, React DOM 19.3.1, React Router DOM 7.18.5, TanStack Query 5.107.1, Lucide React 1.72.0, openapi-fetch 0.17.0.

Development packages: Vite 8.3.8, React Vite plugin 6.3.0, TypeScript 5.9.3, ESLint 10.14.0, @eslint/js 10.0.1, typescript-eslint 8.72.2, react-hooks lint plugin 7.1.1, react-refresh lint plugin 0.5.7, globals 17.14.0, Prettier 3.10.0, Vitest 5.1.0, jsdom 31.0.0, Testing Library React 16.3.3 / jest-dom 7.0.1 / user-event 14.6.9, Playwright 1.65.0, axe Playwright 4.14.0, openapi-typescript 7.13.0, @types/node 24.19.2, @types/react and @types/react-dom 19.3.0. The manifest is authoritative for exact inventory.

## Design assets and tokens

All ten approved source screens were inspected, including both browser-mobile and iPhone experiences. Their unchanged PNGs, original filenames and SHA-256 hashes are retained under `docs/design-reference/`. Source assets include no editable document, font file or vector icon/artwork masters. Six small geometric SVGs faithfully reconstruct the approved sample shapes for development preview; they are not production catalog artwork.

The black/purple palette follows Foundations exactly: background `#09080D`, surfaces `#111018`/`#171421`/`#1F1929`, border `#302A3A`, text `#F7F5FA`/`#AAA4B5`/`#777181`, primary `#8B5CF6`, bright `#A78BFA`, lavender `#C4B5FD`, tint `#2D2042`. Display/page/section/track/artist/metadata sizes are 56/32/22/16/14/13px, expressed as rem. Spacing, weights, radii, focus outlines, elevations, material parameters, safe areas and shell geometry are centralized.

Computed solid-surface contrast examples: Text on Background 18.43:1; Text 2 on Elevated 7.07:1; Lavender on Tint 8.14:1; dark text on Bright button 7.33:1. Glass/disabled states require contextual review; these four calculations do not claim every possible composited background. The exact muted swatch is retained without using it for ordinary readable body copy.

The supplied PNGs do not identify their font. System sans-serif and Lucide are documented implementation substitutions, not purported original assets. Warning is an explicitly supplemental semantic token. Full derivation and limitations are in [DESIGN.md](DESIGN.md).

## Desktop and mobile shell

Desktop preserves the approved NOCTA sidebar, primary navigation, playlist region, top search placement, main content width and persistent full-width player dock. The development preview uses the approved quick mixes and recommendation/release composition for visual review. Live Home shows truthful empty/unavailable states.

Mobile follows the approved iPhone Home: a distinct mobile header, featured-content composition in the visual preview, horizontally scrollable recommendations, track-row spacing, rounded mini-player region and five-item floating bottom bar. It does not shrink desktop. Browser safe-area variables reserve space for floating controls; a ResizeObserver adjusts the player offset when the tab bar grows with text size. The controls remain separate from the opaque content layer.

Shared interaction foundations include labeled 44px controls, visible focus, arrow/Home/End keyboard tabs, keyboard menus with focus return, Escape-dismissable tooltips, native modal inertness with deterministic Tab/Shift+Tab cycling, trigger-focus restoration, drawer and dismissible sheet presentations, swipe-down handle dismissal, and accessible status/error/toast feedback. The sheet is a single-height scrollable foundation; multi-detent player/queue behavior is deferred.

CSS glass uses restrained dark translucency, backdrop blur, saturation and edge highlights on the functional layer only. Opaque fallbacks exist for unsupported blur, increased contrast, exposed reduced-transparency preferences and forced colors. Reduced motion disables transitions/animation. No refraction simulation or large animated blur is added.

Only Home and actual fallbacks are enabled in production. Planned navigation is visibly unavailable and explained, rather than leading to fake pages. `/design-preview` and `/design-system` are lazy development routes; production JavaScript excludes their modules, sample metadata and artwork.

## API and authentication foundations

The actual backend integration guide, final reference, architecture and OpenAPI 3.0.3 were read. All 126 operations/96 paths are generated into TypeScript without changing the schema. The typed client derives paths, methods, bodies and responses from it. Its origin is validated; it uses bearer headers from memory, omits cookies, supports AbortSignal, normalizes backend envelopes and ingress failures, preserves request IDs and Retry-After, handles 204 responses and validates pagination origins without rewriting opaque cursors. The client rejects unexpected origins and media-ticket requests at the bearer boundary.

TanStack Query supplies conservative cache/retry defaults. Session replacement/clear cancels and clears cached work. No automatic refresh or persistent token storage has been implemented. ProtectedRoute prepares an authenticated outlet but does not infer server authorization or redirect into a nonexistent login page. No API requests are made by the shell. Full rotation, expired-session UX and native browser media integration remain later work, with their exact backend contracts documented in [ARCHITECTURE.md](ARCHITECTURE.md).

## Verification results

| Verification                           | Result                                |
| -------------------------------------- | ------------------------------------- |
| TypeScript project checks              | Pass                                  |
| ESLint, zero warnings                  | Pass                                  |
| Prettier format checks                 | Pass                                  |
| Vitest component/routing/API tests     | 24 passed                             |
| OpenAPI generated-type drift           | Pass                                  |
| Vite production build                  | Pass                                  |
| Playwright real Chromium browser tests | 10 passed                             |
| Runtime dependency audit               | Zero reported vulnerabilities         |
| Backend scope check                    | No pre-existing tracked file modified |

Browser runs cover 1440×1114 desktop, 768×1024 tablet, 393×852 iPhone-sized viewport, 320×740 compact phone and 844×390 landscape. Every viewport renders the live shell and approved sample preview without document horizontal overflow or browser exceptions. Axe WCAG A/AA/2.1 AA scans report no violations in the tested live-shell viewports and component showcase. This is automated coverage, not a complete accessibility certification or screen-reader/device audit.

Additional browser checks verify keyboard skip link, enlarged text at 200%, dialog focus/Escape/restoration, drawer and downward sheet dismissal, sample menus/toasts, reduced motion/increased contrast and manual opaque-material fallback, safe-area spacing, no accidental API traffic, and production exclusion of sample routes/data/assets. Two issues found in the first browser pass—enlarged mobile-header overflow and reverse-tab wrapping—were fixed and rerun successfully.

Actual local screenshots are in `docs/verification/`: desktop/tablet/iPhone/compact/landscape versions of both live shell and populated preview, plus a 200% text rendering. The renders were visually reviewed against the original desktop/iPhone PNGs. The explicit preview notice adds vertical space; minor font/icon/optical-glass differences are documented instead of claiming pixel-perfect native parity.

The independent local dev server starts on port 5173. A production build also serves locally through Vite preview on port 4173. Commands and production hosting requirements are documented in the frontend README. Local results do not establish the outcome of the remote GitHub Actions run.

## Known limits and next work

- The three exact requested liquidglassdesign.com gallery URLs are blocked by the cloud network policy (403). Approved source exports and the linked Apple skill supplied the accessible material guidance.
- Original font/vector/icon masters were not supplied. No nonexistent asset is claimed as integrated.
- CSS glass approximates the approved material; real iOS Liquid Glass optics and universal OS Reduce Transparency propagation are not available to ordinary web CSS. Safari/WebKit and physical iPhone safe areas still require validation.
- No live catalog/auth/audio integration or feature pages are delivered in M1. All design sample data remains development-only.
- New static frontend hosting, SPA rewrites, production CSP and deployed CORS integration still need deployment work; the backend deployment was left unchanged.
- Later frontend milestones remain subject to the user's next brief: real authentication/session refresh, catalog/discovery/search/library, media playback and queue, upload/creator flows, social/account UX and final deployment integration. Their ordering is not inferred as an approved plan here.

**Milestone 1 stops here. Frontend Milestone 2 has not been started.**
