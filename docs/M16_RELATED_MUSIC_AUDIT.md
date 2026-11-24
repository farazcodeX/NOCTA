# M16 Related Music audit

## Public API and ranking

Track Detail previously fetched the track and its discussion. Discovery already
exposed an anonymous operation, `discovery_tracks_retrieve`, through
`apps/discovery/urls.py` and `Browse.get` in `apps/discovery/views.py`.

```http
GET /api/v1/discovery/tracks/?mode=related&track=<seed-uuid>&page=1&page_size=4
```

The standard page has `count`, nullable `next` and `previous` URLs, and an
ordered `results` array. Default page size is 20, capped at 100. An invalid
seed UUID produces 400. A seed outside public discovery produces 404, even
when its owner can access the separate Track Detail operation. A valid seed
with no qualifying peers produces 200 with zero results.

Both seed and candidates use `public_tracks()` in `apps/discovery/queries.py`.
They must be public, published, undeleted, untaken-down, have ready audio and
an active public owner. The shared moderation predicates exclude hidden or
quarantined tracks and suspended owners. The seed UUID is explicitly excluded.
The score sums three independent signals, each at most once per candidate.

| Match | Weight |
| --- | ---: |
| Any shared active, public, unsuspended credited artist | 4 |
| Same nonempty genre | 3 |
| Any shared stored tag | 2 |

Ownership alone earns no artist credit. Tags use PostgreSQL JSON containment.
A correlated artist existence check and per-track tag conditions preserve one
row per UUID, even with several matching artists or tags. Scores must exceed
zero. Ties sort by descending publication time (nulls last), then ascending UUID.
Page numbers are deterministic for an unchanged catalog. Concurrent catalog edits
can move page boundaries. The discovery client deduplicates accumulated pages.

## Data supply and presentation

`apps/catalog/serializers.py` returns normal track metadata, including UUID,
title, visible artist identities, genre, tags, nullable duration in seconds,
nullable application-served artwork URL, publication state, dates and social
summary. The numeric score and playable URLs are absent. Missing artwork and
artist names do not disqualify an otherwise matching track. A seed lacking
all three signals has no matches.

A read-only count in the local development database found zero tracks in total.
The public API independently returned count zero. In the disposable Track Detail
fixture, Midnight Run matched Broken cover study first, followed by lower-ranked
public tracks. The browser loaded a second page with four additional rows.
No data was inserted into the development catalog and no backend change was needed.

The new section sits between the description and discussion. It uses TrackLine,
Cover with the discovery URL guard and missing-image fallback, the existing type,
spacing, dividers, icons, focus rings and touch targets. Four rows load initially.
A loading placeholder reserves row space, the empty state occupies one line, and
errors stay within the section. A denied refresh removes previously rendered rows.
Authenticated owners can still open their private detail page without issuing a
related discovery request.

The cached Apple Design Skill and its HIG layout, accessibility, focus and
loading references informed the flat content surface, artwork alignment,
keyboard order and reduced-motion behavior. The tracked NOCTA guide at
`docs/APPLE_DESIGN_LANGUAGE.md` is the project's design authority. No separate
frontend copy exists. Direct requests to Apple's HIG, Liquid Glass Gallery and
MotionSites returned proxy CONNECT 403. Existing navigation and player materials
carry the glass treatment. The section uses the existing button feedback.

## Fetching, playback and access

`useCollection` in `frontend/src/features/discovery/data.js` keys pages by
operation, query (including seed UUID) and page size. The hook forwards the
abort signal to the anonymous API client and validates page shape and next-page
origin/path. It inherits the application cache's 20-second freshness and
bounded retry for transient server failures. Track Detail mounts the section
only after loading eligible detail metadata. Routing to another UUID starts a
separate observation. No previous-seed placeholder data is reused.

PlayTrack uses the global player's play/toggle actions and its live playing
state. QueueTrack calls enqueue, which removes a prior entry with the same ID
and appends the track to the existing queue. Browsing and enqueueing only use
metadata. On play, the player retrieves detail again, obtains a session ticket
for authenticated playback or uses the public stream for guests. Server media
checks remain authoritative. A missing asset can fail at playback even after
discovery reports ready metadata. The existing player displays the error and
owns retry, source changes, position and renewal. There is no additional audio
element or ticket path.

## Focused local verification

From the repository root, with the local PostgreSQL environment loaded:

```sh
.venv/bin/pytest -q tests/test_discovery.py::test_related_deterministic_and_private_seed
git diff --check
```

From `frontend/`:

```sh
npm test -- src/features/track/RelatedMusic.test.jsx src/features/track/track.test.jsx src/features/playback/playback.test.jsx
npm run lint
npm run format:check
npm run contract:check
npm run build
CHROMIUM_EXECUTABLE_PATH=/usr/bin/chromium node --input-type=module -e "import {runIntegration} from './scripts/integration-backend.mjs'; await runIntegration({kind:'track',port:8016,config:'.m16-local.config.mjs'})"
CHROMIUM_EXECUTABLE_PATH=/usr/bin/chromium node --input-type=module -e "import {runIntegration} from './scripts/integration-backend.mjs'; await runIntegration({kind:'playback',port:8016,config:'.m16-local.config.mjs'})"
```

The two browser commands used a temporary Playwright config to leave the
development server on 5173 running. It used port 5196 for Vite, Chromium at
`/usr/bin/chromium` and one worker. The track run selected
`tests/real-track/related.spec.js`. The playback run selected
`tests/real-playback` with `grep: /signed-in related track/`. Both tests are
also discovered by their respective checked-in integration configurations.

34 component tests, one existing PostgreSQL discovery test and four real-backend
browser tests passed. The browser verified pagination, detail navigation,
keyboard order and focus, touch targets, queue membership, zero media requests
while browsing, and axe scans at 375, 768 and 1440 pixels. Signed-in playback
started with one initial ticket and continued on the same audio source across
navigation. ESLint, Prettier, 129 API operation checks and the production build
passed. Vite reported a 567.26 kB minified JS chunk above its 500 kB warning
threshold. Backend files and the API schema did not change. Ruff, schema export,
full backend and unrelated milestone suites were outside this verification.
