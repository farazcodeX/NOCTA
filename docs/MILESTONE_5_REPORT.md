# Milestone 5 — search and discovery handoff

Date: 2026-11-10. Backend only. Milestone 6 has not started.

## Repository and baseline

Started from the actual remote `feat/milestone-4-audio-pipeline` HEAD
`1b6dcdc5060cf95f273a26d332e94d0d8b015b18`. New branch:
`feat/milestone-5-search-discovery`. The final commit is the commit containing this
report; the handoff supplies its exact hash. Historical branches are not modified.
The starting branch contains staged uploads, media versions, isolated processing,
Nginx/session-ticket delivery and subsequent scoped CI security-policy fixes.

First untouched baseline check:272passed/1failed (one invalid-range fixture's
underlying media was not ready). Immediate complete repeat:273passed,0failed,
0skipped in36.22seconds; lint/format/check/drift/strict schema all passed. Both runs
are recorded rather than suppressing the intermittent failure. No baseline assertion
was removed or weakened. A baseline migration fixture was adapted to reconstruct
its historical models from the migrations actually applied after rollback: the old
assumption that no other app depends on audio is invalid once discovery references
MediaVersion. Every preservation assertion remains intact.

Inspection found legacy discovery already used likes+2*reposts and created_at, and
legacy social/moderation models/routes already existed. M5 preserves those social
features without extending them, replaces discovery scoring with qualified playback
activity, and uses genuine publication timestamps. No new Python package, broker,
cache service or search server is added. django.contrib.postgres is enabled and
PostgreSQL pg_trgm is provisioned by migration.

## Search implementation

- One public unified `/search/` endpoint supports track/profile/artist/playlist
  categories. Default all returns track/profile/playlist without duplicating artists.
- Functional GIN simple-language full-text indexes cover actual entity fields;
  lowercase heading GIN trigram indexes support substrings/typos. No stale duplicate
  entity/search projection is created. Native PostgreSQL expression indexes update
  automatically on writes. Source/credit candidates are unioned in SQL, then current
  public policy is applied and rank calculated. Artist/profile matching includes
  public username/display names/biography; owner/credit joins respect profile privacy.
- Query input: NFKC, lowercase, whitespace folding; empty returns empty page; otherwise
  2–200characters and<=12words, checked again after normalization. Control characters
  are rejected. Plain tsquery and parameterized ORM/SQL handle punctuation safely.
- Score: exact heading100, prefix50, substring20, plus weighted FTS rank and trigram
  similarity; public owner/artist name match adds10. Heading FTS weight A, biography/
  description D, other metadata B. Scores are deterministic heuristics, not learned
  probabilities. No English stemming or accent/transliteration claim is made.
- Track filters: genre,tag,artist,title,published_after/before,duration_min/max.
  Playlist creator is supported in search; legacy playlist discovery also supports
  genre through eligible public member tracks. Non-relevance search sorting requires
  type=track and supports recent/oldest/popular/trending. Client field names never
  become raw ordering expressions.
- Page-number pagination retains20/default100maximum and deterministic UUID ties.
  Snapshot stability under concurrent catalog/ranking writes is not promised.

Public filtering precedes ranking/counts: public/published/ready/undeleted/
untaken-down track with active public owner; public/active profiles; public
undeleted/untaken-down playlists with active public owner. Even the owner cannot
search private library items on these public endpoints. Existing owner-library
APIs remain separate. Private credits do not match; playlist member text is never
indexed into its public title/description and hidden items are omitted from results.
No authorization response cache exists.

## Discovery and taxonomy

Existing `/discovery/` remains compatible as a track-feed route; new
`/discovery/tracks/` provides an explicit name. Recent uses Track.published_at,
not creation time. Playlist now records first-public published_at through catalog
services; edits/republication preserve it. Historical unknown dates stay null,
not invented. Recent playlists put unknown dates last. Artist discovery includes
both actual owners and credited artists; it does not invent activity timestamps.

Genre/tag lookup reuses existing genre strings and bounded JSON tags, normalizes
and groups labels across eligible public tracks, and exposes public track counts.
No duplicate taxonomy entities or fictitious centrally managed taxonomy are added.
Exact label/q lookup and paginated genre/tag listing feed the existing track filters.
Taxonomy aggregation remains a live query, with a future projection only if measured
catalog size justifies its maintenance and invalidation cost.

Popularity sums qualified daily listener/track credits over the retained90 UTC
calendar days by default. Trending sums the configurable last7 UTC calendar days,
including today (today-6 through today). These are recent unique-account-per-day
attempts, not rolling168hour windows, lifetime human listeners, velocity or time
exponential decay. Zero-activity eligible tracks remain with score0; ties use genuine
publication then UUID. Existing likes/reposts are not converted into fake plays.

Related candidates must be public/ready and differ from the public seed: shared
public artist4 + same nonempty genre3 + any shared tag2, with score>0 and publication/
UUID tie-breaking. EXISTS/JSON filters avoid duplicate rows. Empty related results
are valid; malformed seed UUID400, hidden seed404. No personal AI/ML recommendation
or listening-history product exists.

## Qualified playback foundation

Three minimal entities implement attempts, deduplication and daily counters:
PlaybackSession binds live AuthSession/user/track/version, server duration, first
stream-handoff time and2hour expiry; PlayCredit enforces unique(user,track,UTCday);
TrackDailyStats enforces unique(track,day) and stores only a count.

Authenticated session initiation is not a play. Actual authorized GET stream handoff
with playback_session UUID must pass the existing range/ticket/file/session checks
and match the initiating user/AuthSession/track/version. HEAD, invalid ranges and
missing files do not record handoff. Completion requires finite progress and server
elapsed time >=min(30seconds,max(0.1seconds,half duration)), <=duration+2 and
<=elapsed+2. Revoked/expired/mismatched sessions fail. A client can still wait/request
bytes/report plausible progress; this cannot prove a human listened or defeat
coordinated account creation.

Hard locked limits:60starts/account/hour,200credited tracks/account/day,1credit per
account/track/day. Approximate configurable DRF throttles are additional. Account then
track/session locks and database uniqueness make simultaneous submissions idempotent;
a new credit and counter increment commit together. No queue is required, no expensive
raw-event aggregation happens per feed, and no competing broker was introduced.

No raw bearer/refresh/ticket credentials, IP address or device fingerprints are
stored. User deletion anonymizes credits (SET_NULL), sessions cascade, and track
deletion cascades metrics. Daily counts contain no listener identity. Daily scheduled
cleanup_discovery removes expired attempts and credits/stats beyond90days by default;
--dry-run never writes. Historic aggregates after identity deletion are not claimed
to be reconstructible from remaining identified credits. Admin exposes read-only
track/day summaries, not a public listener history or editable ranking counter.

## APIs and compatibility

Exactly five operations are added; all85 M4 operations remain, for90total:

| Method | Relative path | Permission / response |
|---|---|---|
| GET | search/ | Public-only, Page<SearchResult> |
| GET | discovery/tracks/ | Public-only, Page<Track> |
| GET | discovery/taxonomy/ | Public-only, Page<{name,tracks}> |
| POST | tracks/{id}/playback-sessions/ | Live authenticated session,201session |
| POST | playback-sessions/{id}/complete/ | Same live session,200credited bool |

Existing discovery artist/playlist paths are reused, including legacy search
parameters; owned-library routes are retained. Playlist adds read-only published_at.
Stream adds optional playback_session; storage, processing, replacement, auth and
HTTP Range behavior are not redesigned. Complete bodies, JSON examples, permissions,
error codes, paging, filters and rate limits: SEARCH_API.md. Detailed policy:
DISCOVERY.md and PLAYBACK_EVENTS.md. Strict generated OpenAPI validates.

## PostgreSQL performance and migration evidence

Migrations add models/constraints/indexes and nullable playlist publication date,
without rewriting historical migrations or resetting any database. Extension creation
requires a suitably privileged migration role or preinstalled pg_trgm. FTS/trigram
indexes cover track/title/description/genre/tags, user/name/biography and playlist
text. JSON tags use GIN; public publication sorting uses a partial B-tree index.
Playback account/time lookup has a composite index; per-day uniqueness/indexes
support bounded daily aggregates. Normal index creation can block writes; production
operators need a migration window or a reviewed concurrent-index rollout.

The new M4-to-M5 PostgreSQL upgrade test preserves existing active version, checksum,
waveform, account quota ledger, AuthSession digest and playlist revision/order, while
leaving unknown historical public dates null. The original M3 upgrade test also
passes with all its assertions intact. Migration drift check reports no changes.

`scripts/verify_search_plans.py` inserts3000 synthetic metadata tracks with assets,
performs EXPLAIN ANALYZE/BUFFERS and rolls back every fixture. These are metadata
query fixtures, not claims of real processed audio or real play counts. Latest
single-run observations (milliseconds, not benchmarks or latency guarantees):

| Query | Execution ms | Natural plan observations |
|---|---:|---|
| Full public search |23.558| Track/credit/owner/asset FK and primary indexes; some scans |
| Text predicate probe |18.889| Sequential scan preferred on small catalog |
| Recent20 |0.196| discovery_publication + asset track index |
| Trending20 |13.915| Owner index and daily aggregate joins |
| Forced-index diagnostic |4.176| track_fts_gin + track_heading_trgm BitmapOr |

The last diagnostic explicitly sets enable_seqscan=off inside a rolled-back local
transaction to prove matching index usability; it is not the natural plan or an
application setting. The application never forces planner behavior. Larger/more
representative datasets need continued plan inspection and tuning. No load/soak
capacity claim is made. Automated unified-search query-count check stays<=5 (fixed
count/page/throttle queries), independent of result count, with no result N+1.

## Validation

Commands from the checkout:
```sh
UV_CACHE_DIR=/workspace/.cache/uv uv run python scripts/check_backend.py
.venv/bin/python scripts/bootstrap.py
.venv/bin/python scripts/verify_search_plans.py
.venv/bin/python scripts/verify_media_http.py
.venv/bin/python manage.py spectacular --file /tmp/nocta-m5-final.yaml --validate --fail-on-warn
docker build --target ci --secret id=proxy_ca,src=/etc/ssl/certs/ca-certificates.crt -t nocta-m5-ci .
```
The hardened CI-stage image was also run against the existing isolated PostgreSQL
container namespace with read-only root, scoped seccomp, cap-drop ALL,
no-new-privileges, temporary media/scratch and read-only locked test dependencies;
it ran real decoder preflight followed by all tests. This local host has no AppArmor
enforcement; the inherited scoped CI profile remains for GitHub's AppArmor host.
Remote Actions results are not claimed from local runs.

The real HTTP helper passed again: actual upload → separate isolated worker → ready
private draft → exact Nginx GET/HEAD/206 slices/open/suffix/seeks →416 →If-Range →
private,no-store →session-ticket revocation/expiry →explicit public publication →
direct internal-location404. It used a temporary database/storage and cleaned up.

New automated coverage includes exact/partial/prefix/multiword/typo/case/Unicode
search; input limits before/after normalization; entity types; filtering/sorts;
private/draft/deleted/moderated/unready/inactive owner/profile/credit/playlist
exclusion; safe taxonomy; recent/popular/trending boundaries; related/privacy;
actual stream handoff; too-short/revoked/expired/cross-user/cross-track/bad-ticket
attempts; hard starts budget; replay and concurrent acceptance; daily consistency;
retention dry-run; throttling; query counts/index presence; first playlist publication;
and M3/M4 PostgreSQL upgrade preservation. No baseline test was skipped or weakened.

Final native verification: **317passed,0failed,0skipped in40.06seconds**
(273baseline +44new cases). Hardened CI-stage container: **317passed,0failed,
0skipped in51.10seconds**, with real isolated decoder preflight passing. Ruff,
formatting (118Python files), Django checks, migration drift, strict schema and
whitespace checks passed. Actual Nginx integration passed. All85 previous API
operations are retained;90total. Remote GitHub Actions status is not accessible
through this environment's blocked API and is not represented as verified.

Exact final container invocation (private .env values are not printed):
```sh
docker run --rm --read-only --tmpfs /tmp:mode=1777 \
  --tmpfs /app/var:uid=1000,gid=1000,mode=0700 --cap-drop ALL \
  --security-opt no-new-privileges:true \
  --security-opt seccomp="$PWD/deploy/media-worker-seccomp.json" \
  --network container:nocta-db-1 --env-file .env \
  --mount type=bind,src="$PWD/.venv/lib/python3.12/site-packages",dst=/opt/test-deps,readonly \
  -e PYTHONPATH=/opt/test-deps -e DJANGO_SETTINGS_MODULE=nocta.settings.test \
  --entrypoint /bin/sh nocta-m5-ci -ec \
  'python scripts/verify_decoder_runtime.py; python -m pytest --ds=nocta.settings.test -q -p no:cacheprovider'
```

The delivered implementation commit contains this report; final push verification
checks its remote ref and a clean working tree. The final message supplies the
actual hash without attempting a self-referential hash inside the same commit.

## Remaining limits and deferred work

- Qualified attempts are not proof of human listening; account farms remain a risk.
  Anonymous playback is deliberately not counted. No royalty/billing claim.
- Public discovery excludes private profiles even if their tracks are public;
  legacy direct playback retains existing policy. This stricter discovery rule is
  deliberate. Personal library remains separate.
- Daily UTC windows, bounded event retention, page-number shifts and unknown
  historical playlist publication dates are explicit consistency limits.
- Taxonomy grouping and exact result counts still cost database work; larger
  catalogs may need projections, cursor snapshots and measured index tuning.
- No result cache, external search provider, new queue, rich taxonomy admin,
  personalized/ML recommendations, new social feature or frontend is implemented.
- Migration role/extension privileges, scheduled retention, backups, patched media
  runtime and deployment smoke checks remain operational requirements.
- Milestone6 has not started.

## Changed files

- `.env.example`
- `README.md`
- `apps/audio/views.py`
- `apps/catalog/discovery.py`
- `apps/catalog/migrations/0004_playlist_published_at.py`
- `apps/catalog/models.py`
- `apps/catalog/serializers.py`
- `apps/catalog/services.py`
- `apps/discovery/__init__.py`
- `apps/discovery/admin.py`
- `apps/discovery/events.py`
- `apps/discovery/management/__init__.py`
- `apps/discovery/management/commands/__init__.py`
- `apps/discovery/management/commands/cleanup_discovery.py`
- `apps/discovery/migrations/0001_initial.py`
- `apps/discovery/migrations/0002_search_indexes.py`
- `apps/discovery/migrations/0003_playbacksession_playback_user_created.py`
- `apps/discovery/migrations/__init__.py`
- `apps/discovery/models.py`
- `apps/discovery/queries.py`
- `apps/discovery/urls.py`
- `apps/discovery/views.py`
- `docs/API_SPECIFICATION.md`
- `docs/DATABASE_DESIGN.md`
- `docs/DEVELOPMENT.md`
- `docs/DEVELOPMENT_ROADMAP.md`
- `docs/DISCOVERY.md`
- `docs/MILESTONE_5_REPORT.md`
- `docs/PLAYBACK_EVENTS.md`
- `docs/SEARCH_API.md`
- `docs/SEARCH_ARCHITECTURE.md`
- `docs/SECURITY_AND_RELIABILITY.md`
- `nocta/settings/base.py`
- `nocta/urls.py`
- `scripts/verify_search_plans.py`
- `tests/test_audio_migrations.py`
- `tests/test_discovery.py`
