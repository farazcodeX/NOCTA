# Public discovery

Public tracks require public visibility, published status, ready AudioAsset,
undeleted/untaken-down state and an active public owner. Legacy ready assets remain
compatible; discovery trusts the existing worker's ready metadata boundary rather
than probing files on every search. A missing file still fails closed at streaming.
Profiles must be public/active, and private credited names are never a search signal.
Playlists must be public, undeleted, untaken-down with public/active owner; their
contents are independently filtered and never indexed as playlist text.

Recent tracks sort by genuine first published_at, nulls last, then UUID. The new
Playlist.published_at records first transition to public through catalog services;
it does not reset on edits/republication. Historical playlist publication time is
unknown and remains null, not fabricated from created_at. Recent playlist sorting
uses that timestamp, with deterministic null placement. Artist discovery includes
public profiles with either eligible owned tracks or credits; it is alphabetical,
not a fabricated recently-active metric.

Popularity is the sum of qualified listener/track/day credits in the last90 UTC
calendar days by default (bounded by retention). Trending uses the last7 UTC
calendar days including today; boundary is today minus6days through today, not
rolling168hours. Both windows are configurable. No time decay or velocity claim
is made; recent daily unique-listener activity is the initial trending signal.
Zero-activity tracks are retained with score0 and publication/UUID tie-breaking.
Legacy likes/reposts remain implemented but no longer determine music popularity.
No data is fabricated or backfilled from ticket creation or social interactions.

Related tracks use additive deterministic metadata weights: shared public artist
4, same nonempty genre3, any shared tag2. A candidate must score>0, differ from the
seed and be publicly eligible. Ties use published_at then UUID. A hidden seed
returns404 even to its owner on this public surface. This is explainable related
music, not personalized recommendation or AI. Shared artist tags are at most the
existing catalog limits (20each); duplicates do not duplicate results.

Tags/genres reuse the existing string/JSON metadata. Existing serializer validation
normalizes them and deduplicates tags; read-time taxonomy additionally lowercases,
NFKC-normalizes and groups labels. No centrally managed Genre/Tag model is created,
so no fake admin taxonomy exists. Use staff/catalog controls for actual catalog
metadata; staff can inspect read-only daily metrics in Admin. Taxonomy counts use a
public-track aggregate with bounded result pagination; very large catalogs may need
an incrementally maintained taxonomy projection, after measurement.

Search candidates use functional GIN text/trigram indexes, JSONB tag GIN and indexed
FK/artist joins; candidates are SQL-unioned to avoid hiding indexed text matching
behind a correlated OR. Final visibility is rechecked in the same SQL statement.
No stale authorization cache exists. Ranking pagination queries use bounded page
results and fixed query counts; exact counts still have a database cost. Daily
statistics aggregate qualified events synchronously in the acceptance transaction,
so feeds never scan raw listening attempts. At most retained daily rows per track
are read. No competing background broker is introduced.
