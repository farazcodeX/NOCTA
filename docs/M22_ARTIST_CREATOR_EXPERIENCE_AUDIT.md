# M22 Artist and Creator experience

## Design and data checkpoint

| Reference inspiration | Existing NOCTA equivalent | Required extension |
|---|---|---|
| MAX portrait and editorial heading | Cover, display typography, flat surfaces | Larger responsive portrait beside artist identity |
| Latest release artwork | Track artwork and existing detail routes | Dated public track spotlight |
| Top songs | Track rows, PlayTrack, QueueTrack | Five public highlights with qualified-play ordering |
| Compact follow controls | Existing FollowControl, Action and focus rules | Placement next to the artist's primary actions |
| Record Shelf rhythm | Discovery's native horizontal shelf | Small co-credit shelf with existing account avatars |
| NeoBeat control rhythm | NOCTA spacing, borders, icon and pill controls | Group actions with existing tokens |

The supplied MAX page informed portrait scale and grouping. The NeoBeat sheet
informed control rhythm. NOCTA uses its existing palette and typography.
The available user-supplied 7.04-second Record Shelf recording informs
horizontal browsing and consistent artwork spacing. No scroll choreography,
new glass treatment or reference request is needed.

A single account is the profile identity. Track.owner is the uploader, while
Track.artists is a many-to-many credit. Albums and releases have no separate
model. Track published_at supports a latest published track when present.
TrackDailyStats persists qualified play aggregates. Shared credits on public
tracks supply a verifiable related-artist signal. Account verification is not
an artist badge. Existing uploads and credits remain distinct catalog tabs.

Existing profile, upload and credit endpoints are retained. Public Discovery
can sort credited tracks by popularity, but does not expose a combined owner
and credit ranking, indicate whether a track has qualified plays, or rank
co-credits. A bounded public highlight endpoint can fill that gap without a
migration or private data.

## Delivered experience

The public profile opens to Overview, where the portrait and identity lead
into Featured or Popular Tracks, a dated latest public track, and a co-credit
shelf. Overview uses its dedicated response. Uploads and Credits keep their
existing paginated APIs and separate ownership and credit semantics.
Followers, Following and Activity remain accessible. A highlight error or
empty response leaves an owned-catalog fallback. Missing portraits and track
covers use Cover's existing fallbacks. The artwork has real profile or track
sources, including intentionally missing and broken fixture artwork.

The desktop layout uses a portrait and identity split, then compact track
rows beside the release card. Smaller viewports stack the music sections.
At narrow widths an existing portrait receives a wide crop and an account
without a portrait keeps compact identity. Related artist names and featured
artist credits are clamped visually with their full accessible text. Artist
links support native horizontal scrolling, keyboard focus and a return link.
Discovery artist links preserve their query context. Track links preserve the
profile path, query and fragment through the existing Track Detail return
mechanism.

The design reuses Cover, TrackLine, Action, PlayTrack, QueueTrack, FollowControl,
Placeholder, BlankState and the M21 shelf layout. Existing spacing scales,
`--r-feature`, `--r-card`, `--line`, `--panel-soft`, `--ink-secondary`,
ink and display typography provide the visual vocabulary. The only shared
component extension is optional PlayTrack tone. The hero uses the accent
play button for the first ranked track. The existing player retains control
of queue, source, position and tickets.

## API, ranking and cache

`GET /api/v1/users/{username}/artist-highlights/` resolves an active public
account and uses the same ready, published and moderation-filtered track
policy as Discovery. It returns a nullable latest release with real
publication date, at most five playable highlights, the ranking mode and
at most six related artists. Tracks come from a union of uploader ownership
and explicit credits, with no duplicate rows. When a track has qualified
plays in the existing popularity window, the list ranks by qualified plays
and includes only positive-play entries. With no qualifying plays the list
uses publication recency. Both branches break ties by track ID. The newest
dated track appears in the release spotlight independent of popularity.

Related artists are active public co-credits on eligible tracks. Rank is
descending count of shared eligible tracks, then username and ID. Scores
stay server-side. There are no album, badge, monthly listener or inferred
artist-relationship records in the response. PostgreSQL coverage includes
latest-released credit vs uploader distinction, positive plays, private
co-credits, drafts, unavailable profiles and a six-query maximum for
nonempty highlights including prefetched credits.

The public request is anonymous through the existing API client and has no
account-specific fields. Query freshness and cancellation follow existing
TanStack defaults, with a public username key in Discovery's invalidation
family. Profile identity and follow state remain session scoped. Follow
success still invalidates Discovery and its personalized shelf. The new
highlight section does not modify M21's recommendation logic.

## References and performance

Consulted the two supplied images, the sampled Record Shelf recording,
NOCTA's tracked design guide, the Apple Design Skill and its mirrored HIG
layout guidance. The Apple Design Skill repository and HIG mirror loaded.
Direct Apple HIG, Liquid Glass Gallery, MotionSites and the Record Shelf
URL returned proxy CONNECT HTTP 403.

| Measure | M20 | M21 | M22 |
|---|---:|---:|---:|
| Initial JavaScript (minified) | 489.04 kB | 491.71 kB | 492.18 kB |
| Initial gzip JavaScript | 146.40 kB | 147.01 kB | 147.09 kB |
| Initial Brotli JavaScript | 127.48 kB | 128.09 kB | 127.97 kB |
| Lazy Profile chunk (minified) | 6.02 kB | 6.02 kB | 9.29 kB |

Compared manifest-recursive initial JS and per-file Node zlib sizes.
M21 was rebuilt from a local Git archive using the same node_modules. The
0.47 kB initial increase includes the operation metadata, artist return
context and shared player-button tone. The 3.27 kB Profile increase stays
behind the existing lazy route. An ordinary populated anonymous Overview
reads the existing profile and one bounded highlights response. It does
not additionally request Uploads or Credits until selected. Avatar and
release image URLs use the existing origin guard and native lazy loading.
The synthetic catalog proves rendered behavior, with real-user timing and
catalog-wide media throughput outside the measurement.

## Verification

Commands from the repo root:

```sh
POSTGRES_DB=postgres POSTGRES_USER=postgres POSTGRES_PASSWORD='' POSTGRES_HOST=127.0.0.1 POSTGRES_PORT=55434 .venv/bin/pytest --ds=nocta.settings.test -q tests/test_discovery.py
.venv/bin/ruff check apps/discovery/{artist_highlights,urls}.py tests/test_discovery.py
.venv/bin/ruff format --check apps/discovery/{artist_highlights,urls}.py tests/test_discovery.py
.venv/bin/python manage.py check
DJANGO_SETTINGS_MODULE=nocta.settings.test POSTGRES_HOST=127.0.0.1 POSTGRES_PORT=55434 POSTGRES_USER=postgres POSTGRES_DB=postgres .venv/bin/python manage.py makemigrations --check --dry-run
.venv/bin/python scripts/export_openapi.py --check
.venv/bin/python scripts/export_api_reference.py --check
git diff --check
```

Commands from frontend:

```sh
npm test -- src/features/social src/features/discovery src/features/playback
npm run lint
npm run format:check
npm run contract:check
npm run build -- --manifest
POSTGRES_DB=postgres POSTGRES_USER=postgres POSTGRES_PASSWORD='' POSTGRES_HOST=127.0.0.1 POSTGRES_PORT=55434 CHROMIUM_EXECUTABLE_PATH=/usr/bin/chromium node --input-type=module -e "import {runIntegration} from './scripts/integration-backend.mjs'; await runIntegration({kind:'social',port:8022,config:'.m22-local.config.mjs'})"
```

The temporary Playwright config selected tests/real-social with one system
Chromium worker. The production preview on 4173 selected `/M22 artist/`.
The separate dev-server regression run on 5192 selected
`/real public profile|real profile transport failure/` because an existing
case imports the unbundled API helper. Both used the same disposable
PostgreSQL image and existing Django social fixture. The production journeys
checked 375, 768, 1024 and 1440 pixels, keyboard co-credit navigation, no
horizontal overflow, and axe on the profile main content. At 375 pixels the
signed-in user followed, played and queued audio, opened Track Detail,
returned to the artist, opened a co-credit identity, returned with the same
source, and verified follow and unfollow in Discovery and a fresh login.

46 PostgreSQL tests and 39 Vitest tests passed. Ruff, Django, migration drift,
strict OpenAPI, 135 frontend operations, ESLint, formatting and the production
build passed. Full backend, production and unrelated milestone suites were
outside scope. There are no album-oriented surfaces because the schema has
track releases only. Custom scroll motion remains deferred.

Final browser results were four production-preview journeys and two existing
dev-server regressions, all passing. The regressions covered owned vs credited
catalog contents, relationship pagination, unavailable profiles, empty profiles,
and profile request failure and retry. Production readiness was outside this
local verification.
