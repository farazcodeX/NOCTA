# M20 frontend performance audit

## Baseline and decision

The exact M19.1 production bundle reproduced the 575.52 kB minified warning.
Every public and protected route had a static import from the route tree.
The build exposed one JavaScript entry and one CSS file. Vite 8.3.8 uses
Rolldown. The installed runtime packages are React and React DOM 19.3.1,
React Router DOM 7.18.5, and TanStack React Query 5.107.1. The lockfile uses
Rolldown 1.2.19. The repo uses inline symbols and CSS motion. It has no
runtime icon package, chart, animation library or bundle visualizer.

Approximate minified attribution from generated source-map spans was React
DOM 207 kB, React Router 92 kB, TanStack Query core 34 kB, staff 36 kB, Studio
29 kB, Safety 19 kB, Library 18 kB, Track Detail and related code 16 kB.
The aggregate also contains shared components, auth, playback, operation
metadata and other application modules. Source-map column spans approximate
code contribution and do not measure compressed transfer or parse cost.
The framework and shared shell are used on public routes. Staff, Studio and
Safety management views contributed substantial initial bytes despite
having no home-page function. No duplicate runtime package was identified
from the installed dependency tree.

## Route and design decisions

The public shell, player provider, Home, Discover, Search, auth/account, Track
Detail and Playlist Detail remain eager. React Router loads account-gated
Library, Notifications, Following activity, Creator Studio, Safety and staff
features through route-level imports. Public profiles and the independent
restricted-account review entry also load on demand. Studio's editor and
the staff review modules have their own existing source boundaries.
The Library track row was extracted so eager consumers can share it without
pulling the Library screen into the entry.

An initial React Suspense trial slowed heading appearance on direct media
routes and added noticeable delays on client navigation. At 375px, the trial
took 430 ms for Track Detail vs 179 ms in the original loopback sample.
Native React Router lazy loading removed most of the delay. Keeping Track
and Playlist Detail eager avoids delaying their data requests on deep links.
The final tradeoff is a 15.0% startup JavaScript reduction. The more aggressive
trial reduced startup JavaScript by about 22%.

The initial pending route uses NOCTA's existing Placeholder inside the shell.
During client navigation, current content remains available while the next
module loads and the shell announces loading. A child error boundary reports
failed chunks with reload and home recovery. The audio provider stays above
routing. Route modules are public assets, while the existing guards continue
to control protected views and API operations. A direct protected link may
download its route module before the render-time guard redirects.

The design checkpoint used NOCTA's tracked design language, the Apple Design
Skill and its mirrored HIG loading guidance. The status and placeholder apply
the guidance about showing feedback while allowing other actions. Direct Apple
HIG, Liquid Glass Gallery and MotionSites requests returned proxy CONNECT
403. No additional reference was needed. The existing visual hierarchy,
materials, artwork, typography, focus and reduced-motion CSS carry through
the change without adding new motion.

## Rendering, requests and artwork

The playback context can notify consumers on position updates. Track cards
and queue controls legitimately read playback state. The measurements did not
attribute a repeatable high-cost render to those updates, so this milestone
leaves the player and lists alone. Shared default queries use 20-second
freshness, five-minute GC and narrow transient retries. Account, track detail,
shared access and inbox queries use intentional feature-specific refresh rules.
Session-bound queries and logout cleanup stay on the existing architecture.
At 375px the cold fixture issued 6 Home, 5 Discover, 3 Track Detail and 2
Playlist Detail requests in both builds before the heading was sampled. This
is a count of observed requests at that point, not an exhaustive network trace.
No redundant fetch or artwork bottleneck justified changing cache policy.

Cover already reserves square geometry, uses width/height, and lazy-loads images.
Private artwork uses authenticated blob requests and cleanup. The fixture does
not contain a representative artwork-heavy catalog, so hero image priority,
image duplication and decode time remain unmeasured. No image format, priority
or presentation change was justified. The M18 development-settings inbox query
budget observation remains tracked separately. Its PostgreSQL assertion passed
under the test settings and was not edited or rerun here.

## Build measurements

Sizes are decimal kB. Compressed columns are Node zlib results summed over
individual files. Initial includes the entry plus the recursive static imports
listed in the Vite manifest. Total includes every emitted JS file. Source maps
are analysis artifacts and excluded. The warning threshold was unchanged.

| Metric | Before | After |
|---|---:|---:|
| Initial minified JS | 575.520 | 489.043 |
| Initial gzip JS | 162.550 | 146.399 |
| Initial Brotli JS | 137.968 | 127.476 |
| Largest JS file | 575.520 | 292.669 |
| Second-largest JS file | — | 166.675 |
| Total emitted JS | 575.520 | 585.586 |
| Total gzip JS | 162.550 | 181.048 |
| Total Brotli JS | 137.968 | 157.415 |
| Initial CSS | 63.931 | 54.190 |
| Initial gzip CSS | 12.216 | 10.685 |
| Initial Brotli CSS | 10.762 | 9.436 |
| Total CSS | 63.931 | 63.935 |

The final entry has five automatically generated shared JS imports totaling
196.374 kB. The largest shared file contains common app/runtime modules.
Total code and separately compressed totals increase because of generated
module boundaries and per-file compression. A user who visits all deferred
features can transfer more code over a complete session. There are no new
dependencies, manual chunks or separately emitted raster/font assets from this
change.

## Browser measurements

Chromium 156.0.8078.79, Node 24.22.3, 900px viewport height, reduced motion,
local production output. The measurement script serves the build on loopback
and intercepts API calls with deterministic empty collections, public detail
fixtures and an ordinary signed-in fixture account. Staff was measured at its
access gate. It does not measure staff-only data, actual artwork distributions,
backend latency or real-user Core Web Vitals. The throttled run uses an
80 ms latency, 250 kB/s downstream, 125 kB/s upstream, 4× CPU slowdown and
disabled HTTP cache. Its static server sends uncompressed bytes. The public
routes are full document loads. Protected route timings start at in-app
navigation with the shell already initialized and the deferred chunks cold.
Heading wait is elapsed until the visible page heading. LCP, FCP, CLS and
long-task figures are sampled at that point. On in-app routes those entries
belong to the current document and are not new page-level measurements.

Single 375px throttled run, in milliseconds. Values are illustrative and
subject to browser scheduling and concurrent local work.

| Route | Heading before | Heading after | Cold JS before → after, kB |
|---|---:|---:|---|
| Home | 3884 | 3359 | 575.520 → 489.043 |
| Discover | 3422 | 2902 | 575.520 → 489.043 |
| Track Detail | 3528 | 2993 | 575.520 → 489.043 |
| Playlist Detail | 3290 | 2719 | 575.520 → 489.043 |
| Account | 266 | 70 | Shell already loaded |
| Library | 1234 | 275 | +3.333 after |
| Notifications | 259 | 276 | +5.309 after |
| Creator Studio | 803 | 361 | +11.917 after |
| Safety | 385 | 260 | +11.153 after |
| Staff gate | 188 | 350 | +8.157 after |

The in-app timing differences are noisy and include pending queries and process
contention. In the unthrottled 375px run, Studio took 35 → 50 ms and Safety
took 29 → 41 ms. First visits can add a chunk request. The repeatable gains
are in bytes. Homepage LCP/FCP samples under throttle were 3592 → 3100 ms at
375px, 4784 → 3216 ms at 768px, and 3512 → 4204 ms at 1440px. Corresponding
CLS samples were 0 → 0, 0.005 → 0.005, and 0 → 0. Unthrottled Home LCP was
356 → 320 ms, 288 → 356 ms, and 304 → 348 ms, respectively. There is no
consistent all-width wall-clock or long-task improvement. The 1440px throttled LCP sample regressed by 692 ms. No horizontal
overflow was observed on measured routes, and INP was not measured.

## Reproduction and focused verification

Run from frontend with the existing lockfile and dependencies. Capture the
first build from the M19.1 source tree before making changes, and the second
from M20. The checked-in measurement harness can analyze either output.

```sh
npm run build -- --manifest --sourcemap hidden --outDir /tmp/nocta-m20-before
npm run build -- --manifest --sourcemap hidden --outDir /tmp/nocta-m20-final --emptyOutDir
CHROMIUM_EXECUTABLE_PATH=/usr/bin/chromium node scripts/measure-route-performance.mjs /tmp/nocta-m20-before
CHROMIUM_EXECUTABLE_PATH=/usr/bin/chromium node scripts/measure-route-performance.mjs /tmp/nocta-m20-final
CHROMIUM_EXECUTABLE_PATH=/usr/bin/chromium NOCTA_PERF_THROTTLE=1 node scripts/measure-route-performance.mjs /tmp/nocta-m20-before
CHROMIUM_EXECUTABLE_PATH=/usr/bin/chromium NOCTA_PERF_THROTTLE=1 node scripts/measure-route-performance.mjs /tmp/nocta-m20-final
npm test
npm run lint
npm run format:check
npm run build
```

The source-map measurement grouped decoded generated spans by package or source
feature. To reproduce the size comparison, walk imports from index.html in
each .vite/manifest.json, then sum each file's length, gzipSync length and
brotliCompressSync length using Node's zlib. Repeat for all JS and CSS assets.
The Playwright tests used the production preview and the existing Django
fixture integration runner with a disposable PostgreSQL 17 instance on
55432. The temporary browser config used one Chromium worker, the preview
at 127.0.0.1:4173, and selected deferred-routes.spec.js plus the anonymous
Range, private ticket renewal, related playback, deferred Library history and
375/768/1440 axe cases from real-playback/playback.spec.js.

Create `.m20-local.config.mjs` under frontend for the focused production run.

```js
import { defineConfig } from '@playwright/test';
export default defineConfig({
 testDir: './tests', testMatch: ['**/deferred-routes.spec.js','**/real-playback/playback.spec.js'],
 grep:/a failed deferred route|direct protected links|playing audio and queue|real session ticket|real anonymous Range|signed-in related track|playback controls at (375|768|1440)px/,
 workers:1,
 use:{baseURL:'http://127.0.0.1:4173',launchOptions:{executablePath:'/usr/bin/chromium'}},
 webServer:{command:'npm run preview -- --host 127.0.0.1',url:'http://127.0.0.1:4173'}
});
```

```sh
docker run --rm -d --pull never --name nocta-m20-test-db -p 127.0.0.1:55432:5432 -e POSTGRES_HOST_AUTH_METHOD=trust postgres:17-alpine
POSTGRES_DB=postgres POSTGRES_USER=postgres POSTGRES_PASSWORD='' POSTGRES_HOST=127.0.0.1 POSTGRES_PORT=55432 CHROMIUM_EXECUTABLE_PATH=/usr/bin/chromium node --input-type=module -e "import {runIntegration} from './scripts/integration-backend.mjs'; await runIntegration({kind:'playback',port:8020,config:'.m20-local.config.mjs'})"
docker stop nocta-m20-test-db
git diff --check
```

API contract, hosted CI, full backend, production and unrelated milestone
suites were outside the verification scope. Creator Studio editing and
staff-only review workflows were not repeated on a deployed environment.

Final verification passed 136 Vitest tests across 17 files and nine
production-preview Chromium cases. Chromium verified application navigation
and playback against the Django fixtures, including a renewed private ticket,
queue and audio continuity through deferred Library navigation and history,
Related Music playback, and axe at 375, 768 and 1440 px. The deliberate
chunk failure left the shell and audio element available. Initial browser
attempts failed on two test locators, one with the wrong sign-in heading and
one matching both the page and player headings. The final selectors identify
the existing sign-in heading and the level-one track heading. An initial
benchmark lint run caught two unqualified browser globals, corrected before
the final lint pass. ESLint, Prettier, production build and whitespace checks
passed.
