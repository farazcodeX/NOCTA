# NOCTA frontend reset and clean JavaScript rebuild

## PR #12 integration correction

Inspection of the actual `main` history established that PR #11 had already merged
`e910d4a` into `main` at `5fd501eef5a277e72f90b6a8fdf962d3ab040827`.
Earlier statements describing the previous frontend as unmerged were incorrect.
Deleting its branch did not remove the implementation already on `main`.

The JavaScript feature branch now merges that `main` commit to resolve the add/add
conflicts. The complete JavaScript frontend tree is retained; the superseded
TypeScript tree and `.github/workflows/frontend.yml` are removed from the merge
result. No TypeScript source/configuration is reintroduced, and backend file
contents remain identical to `3bab5fd`. This merge updates the feature branch only;
`main` and the completed backend branches are not changed.

CI's failure occurred before browser testing, during Playwright's APT dependency
installation: Ubuntu mirror DNS failed. The workflow now uses the Chrome executable
already provided by the Ubuntu hosted runner. It reports the browser version and
runs all browser tests, with no APT update and no skipped tests. Missing Chrome
fails explicitly. Local installation instructions remain available for machines
without a browser.

Follow-up validation passed: the full frontend check (22 Vitest tests, lint,
formatting, language/contract checks and production build) and all 10 Playwright
tests with `CI=true` using local Chromium. The runner-image software inventory
confirms preinstalled Google Chrome. These local results do not establish a
successful remote Actions rerun.

## Repository reset

The verified backend starting point is `feat/milestone-8-production-readiness` at **`3bab5fd234cad72013300608038cddf5db861778`**. The working tree was clean before reset work.

The discarded branch was `feat/frontend-m1-foundation`, exact local/remote HEAD **`e910d4a49a676aa631a0d9435765299ff88a22e7`**. Comparison with the backend found exactly one unique commit, containing 91 newly added frontend/design/test/documentation files and its frontend CI workflow. No backend fix, migration, pre-existing tracked file modification or unrelated commit was present. The complete unique commit and file inventory were inspected before deletion.

All ten original design PNGs, original names and SHA-256 references were preserved first. The previous design notes were also preserved as historical material. The old development process was stopped; after switching to the verified backend baseline, only the old ignored frontend artifacts were removed. No frontend source or build setup was used as the new application's starting point.

| Action                                               | Result                                                                                                                                                  |
| ---------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Old local frontend branch                            | Deleted                                                                                                                                                 |
| Old remote frontend branch                           | Deleted; absence verified with `git ls-remote`                                                                                                          |
| New branch                                           | `feat/nocta-react-javascript`, created directly from the backend commit                                                                                 |
| Old frontend ancestry                                | Fresh source initially based on the backend; subsequent main merge reconciles already-merged history while retaining only the JavaScript implementation |
| Backend branch/history and all historical local refs | Preserved unchanged                                                                                                                                     |
| `main`                                               | No merge, reset or update performed                                                                                                                     |
| PR #11                                               | Already merged into main; established subsequently through fetched Git history                                                                          |

The API remains inaccessible, but fetched Git history establishes that PR #11 was merged before the reset. Remote branch deletion succeeded independently. The final new commit identifier is supplied with the delivery message; this report is included in that commit.

## JavaScript-only implementation

The new application was written from scratch in React.js, JavaScript and JSX with Vite, React Router, TanStack Query, CSS and HTML. No previous components, configurations, generated API definitions or application architecture were copied or converted.

There are no `.ts`, `.tsx`, `.mts`, `.cts`, `tsconfig` files, TypeScript compiler, TypeScript lint layer, TypeScript type generator or TypeScript build steps in application sources/configuration. `npm run validate` checks the source tree and direct dependencies, checks ordinary JavaScript syntax and runs JSX-aware ESLint. `npm ls typescript` shows no installed compiler. Dependencies may carry ordinary declaration metadata; this does not introduce application TypeScript or a compiler requirement.

The runtime operation catalog is plain JSON extracted from the actual backend schema, not TypeScript-generated definitions.

## Preserved design materials

`design/originals/` contains all ten original approved PNGs under their original names: Home, Playlist, Track detail, Foundations, Mobile web Home/Now Playing, and iPhone Home/Now Playing/Queue sheet/Search. Every source image hash was checked before removal and again after preservation. `design/manifest.json` maps filenames, prior normalized reference names and SHA-256 values.

`design/archive/previous-design-notes.md` preserves the prior visual handoff notes verbatim. Its implementation references are historical, not new architectural instructions. Fresh design documentation lives in `design/SPECIFICATION.md`, including palette, type, dimensions, source constraints, mobile behavior, materials and visual comparison.

No font files, editable design source, original icon vectors or independent artwork masters were provided. The new application uses the platform system font and newly authored SVG symbols. Six geometric sample artworks were redrawn from the approved PNG shapes. They are isolated to the development review and are not presented as live catalog content.

The requested Apple design skill was applied to mobile and glass design principles. The three requested gallery URLs were retried and remain blocked by the cloud proxy with `403 Forbidden`; their exact URLs and accessible source alternatives are recorded in the specification. Their unseen contents were not invented.

## Application structure and components

| Directory                         | Responsibility                                                                            |
| --------------------------------- | ----------------------------------------------------------------------------------------- |
| `src/application`                 | App root, provider composition, query/cache defaults                                      |
| `src/routes`                      | Public route tree, error/not-found recovery and route tests                               |
| `src/layouts`                     | Desktop rail, shell, mobile tabs and persistent player region                             |
| `src/components`                  | Shared controls, fields, media elements, notices, tabs, menu and presentations            |
| `src/design-system`, `src/styles` | Central tokens, global semantics, reusable primitives, responsive frame/page styles       |
| `src/services`                    | Fetch client, API origin rules, normalized errors, generated plain JSON operation catalog |
| `src/authentication`              | Atomic in-memory token pair and protected-outlet boundary                                 |
| `src/features`                    | Honest Home state and development-only design-review/style-guide modules                  |
| `src/hooks`, `src/utils`          | Measured mobile bar height and trusted pagination                                         |
| `src/assets`                      | New reference-only geometric SVGs                                                         |
| `scripts`, `tests`                | Source-language audit, contract sync, DOM support and browser verification                |

Reusable components include button/icon actions and variants, labeled text/search fields, artwork, cover/playlist cards, track rows, artist tiles, section headings, status indicators, skeletons, empty/error states with retry, dismissible toasts, keyboard tabs, an arrow-key action menu and one shared modal/drawer/bottom-sheet presentation foundation. Icon actions include accessible text and native title hints. No large UI framework or state-management package was introduced.

The Home shell has no fake API responses. No discovery, search, sign-in, upload, social, waveform, queue or actual audio feature was started. The player is a static placement foundation. Only functional navigation is enabled; future entries are explicitly unavailable instead of fake links/pages.

## Dependencies

All direct versions are exact and reproducibly locked in `package-lock.json`; package manager npm 11.9.0. Tested Node 24.22.1, declared floor 24.15 in the supported Node 24 LTS line.

Runtime: React 19.3.1, React DOM 19.3.1, React Router DOM 7.18.5, TanStack Query 5.107.1.

Development: Vite 8.3.8; React Vite plugin 6.3.0; ESLint/@eslint/js 9.39.5; eslint-plugin-react 7.37.5; react-hooks plugin 7.1.1; globals 17.14.0; Prettier 3.10.0; Vitest 5.1.0; jsdom 31.0.0; Testing Library React 16.3.3, jest-dom 7.0.1 and user-event 14.6.9; Playwright 1.65.0; axe Playwright 4.14.0. ESLint is pinned within the JSX plugin's compatible peer range; no forced/legacy peer resolution is used. There is no direct icon library, typed fetch client, TypeScript dependency or generated-type tool.

## Desktop, mobile and material results

Desktop follows the preserved black/purple design: NOCTA rail, Home/Search/Library placement, playlist region, top search/account positions, main content region and full-width persistent player. The design-review route reproduces the compact mix grid and five-card recommendation/release rows. The normal live Home uses honest availability/empty copy because the catalog is a later feature.

The mobile shell follows the separate iPhone design: 34px Home title, circular header actions, featured reference composition, horizontal recommendations, track rows, mini-player and five-item floating navigation. It is not a scaled-down desktop layout. CSS safe areas and measured tab height preserve separation when text grows. No simulated native status bar, keyboard or phone frame is drawn.

Central CSS tokens reproduce the exact twelve approved palette swatches and typography hierarchy. Layout, spacing, borders, surface elevation, radius, focus and material parameters are centralized. The desktop greeting has its own measured screen-specific scale; generic page typography retains Foundations' scale. Intermediate viewport behavior is inferred where no original export exists.

Liquid Glass is limited to floating navigation/player and transient presentations. Opaque content remains solid. CSS uses restrained backdrop blur, neutral dark fill, a light edge and saturation. Reduced motion, increased contrast, exposed reduced-transparency preferences, unsupported blur and forced colors have fallbacks. The development guide also offers an explicit opaque-material toggle.

Browser-native dialog inertness is supplemented with deterministic Tab/Shift+Tab cycling, Escape dismissal, trigger-focus return and body-scroll restoration. The sheet supports downward handle dismissal as well as an explicit close action. It is a single-height scrolling foundation; native multi-detent behavior is deferred.

## Backend/API foundation

Read the actual Milestone 8 React integration guide, final API reference and OpenAPI schema. All **126 operations over 96 paths** are synchronized into the plain JSON catalog with a canonical schema hash. Contract checking prevents silent drift or invented endpoints.

The central fetch client uses actual operation identifiers/methods, encoded required path parameters, allowlisted query keys, JSON/FormData handling, omitted cookies, in-memory bearer credentials, AbortSignal and optional idempotency headers. It retains 204 semantics, backend error codes/details, request IDs and Retry-After. Proxy HTML is never trusted as UI content. Pagination is restricted to the trusted API origin/prefix without decoding or rewriting opaque cursors.

Tokens are only an in-memory atomic pair; no persistence, fake login or automatic refresh loop exists. The protected-outlet foundation is tested separately without exposing an empty account page. Query retries are bounded and avoid auth/rate-limit/mutation loops or early Retry-After retries. Session changes cancel and clear cached work.

Full authentication/rotating refresh, media-ticket and native Range playback integration remain later milestones. No Django behavior, canonical schema, backend documentation, database migration or deployment configuration was changed.

## Verification and browser review

| Check                                          | Result               |
| ---------------------------------------------- | -------------------- |
| Fresh dependency installation with `npm ci`    | Pass                 |
| JavaScript-only source/config/dependency audit | Pass                 |
| JavaScript syntax and JSX validation           | Pass                 |
| ESLint with zero warnings                      | Pass                 |
| Prettier                                       | Pass                 |
| Plain JSON backend contract drift check        | Pass, 126 operations |
| Vitest                                         | 22 passed            |
| Real Chromium Playwright                       | 10 passed            |
| Vite production build                          | Pass                 |
| Original design SHA-256 check                  | All ten match        |
| Protected branch/file scope                    | Verified unchanged   |

Real-browser screenshots and visual review cover **1440px desktop, 1280px laptop, 1024px tablet, 768px viewport, 393px mobile and 375px compact mobile**. Each size renders both the live shell and approved reference composition without horizontal document overflow, browser exceptions or accidental API calls. Screenshots were inspected against the original desktop and iPhone exports. Alignment, color, spacing, card presentation, type hierarchy and floating layers were reviewed, rather than treating compilation as visual verification.

Additional browser checks cover keyboard tabs/menus, native presentation focus and dismissal, enlarged mobile text at 200%, safe-area spacing, reduced motion, contrast/opaque materials, fallback recovery and production exclusion of development routes/sample music. Axe WCAG A/AA/2.1 AA scans find no violations in the tested live shells and guide. This is automated coverage, not a full accessibility certification or physical-device audit.

An initial component test caught helper copy being included in the field's accessible name. The label and help text were separated; the entire check and browser suites then passed.

Actual evidence lives under `docs/screenshots/`: live and approved views at all six widths, plus enlarged text. Browser optical differences from native glass, missing original font/icon masters and inferred intermediate layouts are explicitly documented. Production correctly shows empty states instead of claiming real music data.

`npm run dev` serves independently on port 5173; `npm run preview` serves the production bundle locally on port 4173. The README includes exact commands and API configuration. The standalone `.github/workflows/frontend-javascript.yml` checks this rebuild without changing existing backend CI. Local passes do not establish the status of a remote Actions run.

## Known limitations and stopping point

- GitHub API access remains forbidden; PR #11 merge status is established from Git history. The old branch itself is deleted locally and remotely.
- The three exact gallery pages remain network-blocked; no original font/vector/icon masters were supplied.
- CSS glass approximates the material and cannot guarantee native refraction or universal propagation of OS Reduce Transparency, particularly in Safari. Physical iPhone/WebKit testing remains necessary.
- No feature-specific API integration, working audio, authentication UI, multi-detent queue sheet or live catalog is included.
- Production SPA hosting, CSP and deployed CORS/HTTPS integration remain deployment tasks. The completed backend was left intact.

The clean JavaScript foundation stops here. No next frontend feature milestone has begun; further feature work requires the user's explicit approval.
