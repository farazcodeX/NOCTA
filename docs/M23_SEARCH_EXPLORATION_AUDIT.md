# M23 Search and Music Exploration

## Starting point

The working tree was clean on `feat/frontend-m22-artist-creator-experience` at `91086b5c1c6d7293eba585a11ad04cdc56904864`. Work took place on local branch `feat/frontend-m23-search-music-exploration`. No AGENTS.md was present under /workspace. The tracked design guide was docs/APPLE_DESIGN_LANGUAGE.md. No second frontend copy was present.

## Catalog, interaction and privacy

The existing Search route synchronized its query, category, filters and ordering to the URL. Its TanStack Query infinite collection fetched the public Django search endpoint anonymously, forwarded abort signals and guarded pagination URLs. Search already supported images, play, five categories, input validation and a 300 ms debounce. Discovery already had eligible-track shelves and a counted genre/tag taxonomy. Profiles and Track Detail already supported contextual navigation.

Search now loads on demand. The initial All results view offers six recent eligible releases per page and links to real genre and tag collections. Wider desktops place the two taxonomy sections beside the shelf. The results view groups each loaded page together with previous pages by kind, in first-appearance order, retaining the backend sequence within each group. It omits empty groups and deduplicates by kind and ID. Results have artwork, profile portraits, existing play and queue actions, and return context for tracks and profiles. The application retains its persistent navigation capsule and single playback provider.

The suggestions are the actual live result links. Down from the input focuses the first result, arrows traverse loaded links, Enter follows the focused link or submits the form, and Escape returns to the input or clears it. Tab still reaches each action. Draft edits immediately hide obsolete matches during the debounce. Queries shorter than two normalized characters show guidance. Counts, errors, backoff and retries use the existing collection UI. Search browser history restores query and category. A second persistent history on a shared computer would retain personal search terms beyond that navigation need, so M23 adds no local or server history store.

Only GET /api/v1/search/ changed. ResultSerializer exposes an additive string field, byline. For a track, a bounded correlated subquery selects the first public, active, unrestricted credited username in username/ID order. The eligible public owner's username is the fallback. Other kinds return an empty string. It identifies one account, rather than claiming to list all credits. The page has no per-row identity requests. All still includes a public person once as a profile. Artists filters public people to those with eligible owned or credited music. NOCTA has no independent creator entity.

The existing PostgreSQL ranking favors exact, prefix and substring heading matches, then uses weighted full text, trigram similarity and credit matches. Relevance ties use date, kind and ID. Explicit track ordering supports recent, oldest, popular and trending. Public visibility, ready audio, active public ownership, moderation, playback authorization and session-scoped invalidation remain in the existing code paths. No migration, dependency or external service was needed.

## Design evidence

The supplied SoundCloud screenshot informed the prominent search entry point and emphasis on actual releases. The supplied Apple Music desktop image informed the browsable artwork shelf and persistent player. The supplied glass player and Control Center images informed the curved edge, restrained blur and visual grouping of interactive surfaces. NOCTA's material recipe supplies opaque, increased-contrast and forced-color fallbacks. Content rows stay solid. We used NOCTA's M21 shelf and M22 profile navigation and inspected the supplied Record Shelf recording's frame sequence. Native horizontal scroll, snap and existing reduced-motion treatment fit this interaction. No outstanding design-reference request.

The Apple Design Skill repository was reachable. The skill text and mirrored HIG layout guidance were inspected. The following live references each returned curl error 56, “CONNECT tunnel failed, response 403”. The SoundCloud announcement was unavailable through its newsroom.

- https://developer.apple.com/design/human-interface-guidelines/
- https://liquidglassdesign.com/
- https://motionsites.ai/
- https://motionsites.ai/?prompt=record-shelf
- https://soundcloud.com/
- https://soundcloud.com/company/newsroom/

Accessible skill source: https://github.com/dickwu/apple-design-skill

## Build and verification

Each build used the existing frontend lockfile and dependencies and `npm run build -- --manifest`. M22 was independently rebuilt from a local archive of the parent. Totals below sum each JS file once by walking the static imports of index.html. Compression is per-file Node zlib with default settings.

| Bytes | M22 | M23 |
|---|---:|---:|
| Initial minified JS | 492178 | 489603 |
| Initial gzip JS | 147091 | 146960 |
| Initial Brotli JS | 127969 | 127834 |
| Deferred Search JS | bundled in initial | 5059 |
| Deferred Search CSS | bundled in initial | 1723 |

The initial minified JS decreased by 2575 bytes. Public search requests load 12 results at a time. Typing uses one result collection for both matching suggestions and actions. This measures emitted assets and local behavior. Production latency and real catalog throughput were outside the measurement.

Commands below used disposable PostgreSQL 17 on loopback port 55434, POSTGRES_USER and POSTGRES_DB set to postgres, an empty POSTGRES_PASSWORD and system Chromium.

- `.venv/bin/pytest --ds=nocta.settings.test -q tests/test_discovery.py` passed 46. Coverage includes public visibility, private credits, account restrictions, ranking, normalization, deterministic pages and the existing bounded query-count assertion.
- From frontend, `npm test -- src/features/{discovery,social,playback,library,track,notifications}` passed 85 tests across eight files. The suite covered stale requests, rapid changes, filters, retry, empty results, account switching, related music, ticket renewal, queue state, collaboration and notification preferences.
- `.venv/bin/ruff check apps/discovery/{queries,views}.py tests/test_discovery.py`, Ruff format --check on the same files, Django manage.py check, export_openapi.py --check, export_api_reference.py --check, npm run lint, npm run format:check, npm run contract:check and the production build passed. The generated frontend contract retained 135 operations.
- `node scripts/test-discovery-backend.mjs` ran 22 Chromium cases. Eleven historical public-catalog/search cases and all seven new search viewport cases passed. Four M21 cases required the playable Midnight Run fixture, which the discovery seed omits. All four passed when rerun using the playback seed intended for those tests.
- Production-preview checks used scripts/integration-backend.mjs runIntegration with one worker. The playback fixture on port 8023 selected “M21 Discovery shelves” and “M23 Search keeps” on preview 4175. All five passed, including real advancing audio across Search → Track Detail → Search, a delayed query and empty results. The discovery fixture on port 8024 selected tests/real-discovery/search.spec.js on preview 4176. Six passed in that run. Rebuilding dist while the 1024px page was open interrupted its lazy profile navigation. That case passed against the stable build on ports 8025/4177 (one test, 7.9 seconds).
- Across the seven viewport cases, Chromium exercised arrow/Enter/Escape navigation, visible keyboard focus, artist return context, the queue, reduced motion, zero document overflow and axe WCAG A/AA rules. The screenshots cover 375×812, 390×844, 768×1024, 1024×768, 1280×800, 1440×900 and 1920×1080. Tablet uses light appearance and the other widths use dark. Additional light desktop screenshots show loading and no matches during playback. These checks used a local fixture catalog. Physical devices, screen-reader speech and other browser engines were not tested.

Screenshots are in [frontend/docs/screenshots/m23](../frontend/docs/screenshots/m23/). Source changes are in apps/discovery/{queries,views}.py, frontend/src/features/discovery/{Search,Collection,Taxonomy}.jsx and search.css, frontend/src/features/social/Profile.jsx, and frontend/src/routes/route-tree.jsx. Generated contract changes are in docs/openapi.json and frontend/src/services/operations.json. Regression coverage lives in tests/test_discovery.py, discovery.test.jsx, and both real-discovery and real-playback search.spec.js.
