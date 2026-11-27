# M21 Discovery personalization

## Data and design audit

Before M21, Discovery used the anonymous catalog list, public listening
aggregates, taxonomy, artist and playlist endpoints. Related Music uses one
public seed's artist, genre and tags. The public policy requires ready audio,
published public tracks, active public owners and moderation eligibility.
Library owns and shares playlists separately. A Like identifies an explicit
track save. Follow records an explicit account choice. Playback sessions
and deduplicated play credits support aggregate popularity. They are not a
complete listening history, so this release leaves them out of personalization.
Playlist contents, notification data, tags and inferred genre preferences are
also excluded. A single interaction does not establish a genre preference.

The personalized shelf will rank public tracks by followed owner or credited
public artist, then by same owner as a recently liked public track. Precedence
follows the directness of the signal. We will show the selected reason and
keep the public catalog available for every visitor. No migration is needed.

I inspected sampled frames across the complete 7.04-second user recording
`20261124-1847-33.1222530.mp4`. The horizontal arrangement, strong artwork
rhythm and selected cover emphasis inform the shelf. NOCTA keeps its own
square covers, palette and typography. Native scrolling and a small cover
lift fit the interaction. Continuous 3D effects and the reference's detail
transition would add complexity to normal track navigation, so this release
uses existing navigation and reduced-motion handling. No further reference
was needed.

The Apple Design Skill and mirrored loading, layout and accessibility guidance
informed the flat content surfaces, stable status feedback and visible focus.
The Apple Design Skill repository was accessible. Direct Apple HIG, Liquid
Glass Gallery, MotionSites and its Record Shelf URL returned proxy CONNECT
403. NOCTA's tracked Apple design language provided the material and spacing
rules.

## Implementation

The signed-in endpoint is GET `/api/v1/discovery/recommendations/`. It uses
the existing discovery throttle and private, no-store response headers.
It returns count, next, previous, and results in the existing page envelope.
Each result contains id, title, artwork URL, public credited artist details,
and one recommendation reason. The page defaults to eight and caps at twelve.
It accepts no account selector and returns 401 to anonymous requests.

The SQL uses correlated existence checks for follows and existing likes.
It considers up to 50 most recent eligible public likes as creator seeds.
A follow matches a track's public owner or a public credited artist. A like
matches another track with the same public owner. Follow matches appear first,
then liked-creator matches. Within each tier, newest publication sorts first,
with null dates last and UUID as a stable tie-breaker. Previously liked tracks
and tracks owned by the current user are excluded. The returned reason comes
from the same SQL expression that selects and orders candidates. The public
eligibility policy is shared with existing Discovery. The test recorded at
most three SQL statements for a ranked page, including artist prefetch.

Public catalog and its genre, tag, artist, sort and playlist experiences
remain accessible. Recommendations appear above the catalog when an account has
eligible matches. Filtered catalog views show only the selected catalog filter.
Anonymous users make no recommendation request and empty results leave the
public catalog visible. Public tracks already present in the loaded personalized
shelf are omitted when the remaining catalog shelf can still show results.
If every loaded public result overlaps, the catalog remains visible and can be
paged. This avoids a misleading empty state in a small catalog.

Recommendation pages append through the existing collection hook. The query
key includes the live session scope. Like and Follow mutations already
invalidate Discovery queries. The existing session boundary cancels and clears
queries on logout and account changes. The request uses the existing auth
client and abort signal, and auth errors cannot display a cached private shelf.

The shelves use square reserved artwork, a native horizontal scroll container,
focusable track links, visible Play and Queue buttons and a brief cover lift
when motion is allowed. Links name their visible title and artist and can
announce the associated recommendation explanation. Missing or broken artwork
uses the established symbol fallback. Public loading placeholders reserve the
cover row. Personalized loading uses a compact announcement. The existing
Track Detail return destination carries the Discovery query string and the
player continues through navigation.

## Performance

Sizes are the manifest entry and its recursive static imports. Compressed
values sum per-file Node zlib output.

| Initial asset | M20 | M21 |
|---|---:|---:|
| JavaScript | 489.04 kB | 491.71 kB |
| Gzip JavaScript | 146.40 kB | 147.01 kB |
| Brotli JavaScript | 127.48 kB | 128.09 kB |
| CSS | 54.19 kB | 55.78 kB |

The new shelf and API operation add 2.66 kB initial JS (+0.54%). M20's deferred
feature boundaries remain in use. The same Chromium production-build harness
issued five initial API requests on anonymous Discovery in both versions. A
signed-in unfiltered view adds one paginated request. Results carry only the
card fields and the selected reason. No player, telemetry or image request is
needed to determine ranking.

One comparable unthrottled synthetic sample measured Discovery heading
appearance at 195 → 173 ms (375px), 166 → 214 ms (768px), and 218 → 245 ms
(1440px). CLS at the same checkpoints was 0.034 → 0.020, 0.019 → 0 and
0.006 → 0.017. These single local samples cannot establish a timing trend.
The fixture browser suite loads real catalog thumbnails, a missing image and
a broken image. Asset quality and large-catalog image throughput remain
unmeasured. Both shelf artwork and offscreen catalog imagery use the existing
lazy-loading and origin restrictions. Page titles, prior headings and return
navigation were checked without introducing any frontend dependencies.

## Verification

From the repo root, with a disposable PostgreSQL 17 container on 55433:

```sh
POSTGRES_DB=postgres POSTGRES_USER=postgres POSTGRES_PASSWORD='' POSTGRES_HOST=127.0.0.1 POSTGRES_PORT=55433 .venv/bin/pytest --ds=nocta.settings.test -q tests/test_discovery.py
.venv/bin/ruff check apps/discovery/{recommendations,urls}.py tests/test_discovery.py
.venv/bin/ruff format --check apps/discovery/{recommendations,urls}.py tests/test_discovery.py
.venv/bin/python manage.py check
DJANGO_SETTINGS_MODULE=nocta.settings.test POSTGRES_HOST=127.0.0.1 POSTGRES_PORT=55433 POSTGRES_USER=postgres POSTGRES_DB=postgres .venv/bin/python manage.py makemigrations --check --dry-run
.venv/bin/python scripts/export_openapi.py --check
.venv/bin/python scripts/export_api_reference.py --check
git diff --check
```

From frontend:

```sh
npm test -- src/features/discovery src/features/track src/routes/routes.test.jsx
npm run lint
npm run format:check
npm run contract:check
npm run build -- --manifest
CHROMIUM_EXECUTABLE_PATH=/usr/bin/chromium node scripts/measure-route-performance.mjs dist
POSTGRES_DB=postgres POSTGRES_USER=postgres POSTGRES_PASSWORD='' POSTGRES_HOST=127.0.0.1 POSTGRES_PORT=55433 CHROMIUM_EXECUTABLE_PATH=/usr/bin/chromium node --input-type=module -e "import {runIntegration} from './scripts/integration-backend.mjs'; await runIntegration({kind:'playback',port:8021,config:'.m21-local.config.mjs'})"
```

The temporary Playwright config selected `tests/real-discovery` with
`grep: /M21 Discovery|real public catalog/`, one system Chromium worker, and
Vite preview at http://127.0.0.1:4173. The playback fixture provides catalog
artwork and synthetic playable audio. The tests verified anonymous browsing,
authenticated follow and unfollow, visible explanations, keyboard and focus
scrolling, axe, and no horizontal page overflow at 375, 768, 1024 and
1440px. The mobile journey queued and played a real fixture track, followed
its detail link and returned with the same audio source.

45 PostgreSQL and 42 Vitest tests passed, and all five Chromium journeys
passed. Ruff, ESLint, Prettier, Django checks, migration drift, strict OpenAPI,
134 frontend operation checks and the production build passed. Preliminary
verification exposed an OpenAPI enum name collision, an early DB connection
before readiness, unnamed shelf links and title-only labels that excluded
visible artist text. Those issues were corrected and checks rerun. An
overlapping browser retry also hit an occupied fixture port. The final run
used an idle port. The suite used local synthetic fixtures. Production,
full backend, and unrelated milestone suites were outside verification.
