# Milestone 6 — social features handoff

Completed 2026-11-10. Backend only; Milestone7 has not started.

## Repository and baseline

Starting branch: `feat/milestone-5-search-discovery`, exact remote HEAD
`b25f79910c4b66818e5aa9bda9aefcf136a34027`. Delivery branch:
`feat/milestone-6-social-features`. The final implementation commit contains this
report; its exact hash is supplied in the handoff. No historical branch is modified.
The working tree is checked clean after commit/push. No Python dependencies, broker,
external service or frontend package is added.

The actual repository already contained Follow, Like, Repost, Comment and Activity,
plus public social routes. These were extended instead of replaced. M2 private
profiles are hidden and cannot be followed; no existing approval/followers-only
access policy exists. Artist identity is the existing User/credit architecture.
Legacy track comments used float seconds; legacy activity had only track targets.

Untouched baseline `uv run python scripts/check_backend.py`: **317passed,0failed,
0skipped in40.92seconds**, with lint/format/system/database/drift/strict schema passing.
The inherited hardened workflow builds a CI stage, drops capabilities, uses read-only
root, no-new-privileges and scoped seccomp/AppArmor policies. That workflow is retained.

## Following

Follow keeps existing UUIDs, unique follower/followee and no-self constraints.
Authenticated identity is the follower; payload identities/counts are ignored. Public
active targets are immediate204 follows; private/inactive/missing404, visible self400.
Sorted user row locks serialize concurrent follows without opposing-user lock-order
inversion. Repeated follow/unfollow is safe. Unfollow can remove an association even
if the target is now private/unavailable. No follow request, approval or rejection
model is invented; following never changes private content authorization.

Existing follower/following lists expose public active counterparts only. Profile DTOs
add read-only `social` with followers_count,following_count,following. Anonymous
following=null; authenticated flags describe that requester's actual relation. Counts
are relational batched aggregates, not writable counters. Me remains the private
owner surface. New relationships can notify their target, but no public follow-graph
activity is broadcast. See FOLLOWING.md.

## Likes and reposts

Existing unique(user,track) relationships are retained. Actor then track locks protect
new actions and their side effects. New PUT actions require current public published
ready undeleted/untaken-down tracks with active public owner. DELETE may remove the
requester's relation after access changes; it never deletes the track or alters
credits. Repeated PUT does not create duplicate relationships/activity/notifications.

The existing self-liked/reposted libraries retain owner-authorized track filtering.
Public activity always rechecks stricter public eligibility, so a repost cannot expose
private/unpublished content. Public user reposts can be browsed through existing
`users/{username}/activity/?kind=repost` with explicit reposter/original-owner metadata.

Track DTOs add read-only likes_count,reposts_count,comments_count,liked,reposted under
`social`. Public counts exclude private/inactive actors; own flags may remain true
for a private requester and are null for anonymous users. The three counts and two
flags use **one SQL UNION aggregate for a whole page**, preserving the original
four-query library/artist test. No denormalized social counters are introduced.
Qualified PlayCredit/TrackDailyStats and M5 popular/trending algorithms remain unchanged;
likes/reposts/comments never count as plays. See LIKES_AND_REPOSTS.md.

## Comments

Existing Comment UUID/user/track/body/seconds are preserved. Canonical offset_ms is an
additive nullable integer; the API exposes timestamp_ms while retaining legacy float
seconds timestamp. Inputs must agree if both are supplied; stored seconds derive from
canonical milliseconds on new writes. Offsets must be0..floor(ready known duration*1000).
Nonfinite/negative/oversized/inconsistent inputs and unknown duration fail400. Body
is trimmed, nonempty and<=2000characters; it is plain untrusted text and clients must
escape it. Author, source track, counters and internal keys are server-controlled.

GET/POST track comments retain pagination, and detail GET/PUT/PATCH extend the existing
DELETE route. Only authors edit/delete; other visible authors403, hidden resources404.
Owned deletion remains possible after source access changes. Edits require eligible
public source and do not emit a new activity/notification. Lists apply track and
current author privacy and select the author without N+1 reads. Supported sort names
are validated, map to allowlisted expressions and add UUID ties.

Optional comment Idempotency-Key uses unique(actor,key), serializes actor writes and
returns the same existing comment for matching payload; conflicting payload409.
Without a key, separate posts intentionally create separate comments. Keys belong to
the lifetime/current state of that comment, not an immutable operation-receipt ledger.
There are deliberately no replies or parent links. Hard deletion is appropriate for
flat comments and cascades linked effects. Existing finite nonnegative representable
seconds are backfilled to milliseconds without rewriting their body/seconds/identity;
unrepresentable values retain null canonical offset. See COMMENTS.md.

## Activity and feed

Activity gains explicit nullable playlist/comment foreign keys, unique nullable
source_key and exactly-one track/playlist constraint. Historical activity remains
unchanged; no history is fabricated. Supported intentional types: like,repost,comment
(existing compatibility), publish_track,publish_playlist. Publication effects are
explicit catalog-service calls within the same transaction, not generic save signals.
Public transitions after M6 create one event per object; retries, edits and subsequent
republishing cannot inflate it. Private/ineligible actors/targets cannot publish a
visible event. Transaction failure rolls back source/effects together.

Feed is fan-out-on-read: indexed Follow actor subquery plus actor/time/UUID Activity
index, current source/profile eligibility predicates and bounded SQL pagination.
Only active public actors and public eligible targets appear, including self sources.
Private/draft/unready/deleted/taken-down or unavailable targets stop appearing on the
next read; physical target deletion cascades. Playlist feed metadata never includes
unfiltered playlist contents. Current eligibility can make a retained event visible
again if its source/profile becomes public again; no stale rendered text is stored.

Default page-number response shape is preserved. Opt-in `pagination=cursor` uses a
24hour signed timestamp+UUID keyset bound to requester/path, maximum100rows and
bounded cursor length. count=null avoids a full count in cursor mode. Equal-timestamp
and newly arriving event tests show no repeated entries. This is a live filtered feed,
not a frozen snapshot. The public user-activity route deliberately remains track-only
for compatibility; personalized feed includes playlist publications. See ACTIVITY_FEED.md.
No feed load/soak certification, external fan-out or personalized ranking is claimed.

## In-app notifications

Notification is the only new persistent model. Recipient/actor, explicit track/comment,
kind, created/read timestamps and dismissal state are structured; rendered text and
raw credentials are absent. DB constraints enforce unique event_key, no-self and
kind/target shape. A recipient/time/UUID index supports reads. New follow notifies
followee; like/repost/comment notify track owner; self-actions do not notify anyone.

Delivery is a transactional database row, not external push or a new worker. The
source action, corresponding activity and notification either commit together or
roll back. Actor/recipient/kind/target/UTCday suppression prevents same-day undo/redo
cycles resetting read/dismiss state. Undo hides follow/like/repost notifications via
live relationship checks. Comment/source/account physical deletion cascades; private
or unavailable actors/targets are filtered at read time. Read timestamps are set once.

Recipient-only REST list, detail, unread count, mark-one-read, atomic bounded bulk-read
and dismissal are implemented. Mixed-recipient bulk requests fail without partial
updates; cross-recipient IDs return404. UUID API resource identifiers are returned,
not internal event keys, private emails, auth sessions or storage keys. REST polling
is sufficient; no email/SMS/push/WebSocket infrastructure is added. No destructive
retention policy is silently imposed on historical activity/notifications. Operators
must plan storage growth and a reviewed retention policy. See NOTIFICATIONS.md.

## API inventory and integration

All90 M5 operations remain; **99total**, with exactly these nine additions:

| Method | Relative path under /api/v1/ | Permission / result |
|---|---|---|
| GET | comments/{id}/ | Authenticated visible/owned comment200 |
| PUT | comments/{id}/ | Active author, validated replacement200 |
| PATCH | comments/{id}/ | Active author, validated partial edit200 |
| GET | notifications/ | Authenticated recipient,Page<Notification> |
| GET | notifications/unread-count/ | Authenticated recipient,{count} |
| POST | notifications/read/ | Owned visible UUID list<=100,{count:updated} |
| GET | notifications/{id}/ | Owned visible notification200 |
| POST | notifications/{id}/ | Owned visible notification,read_at200 |
| DELETE | notifications/{id}/ | Owned notification,dismiss204 |

Existing PUT/DELETE follow/like/repost, comments GET/POST/DELETE, feed, user activity,
follower/following and private libraries are reused. Existing auth/session/media/search
routes and field names are preserved; profile/track social and comment author/ms/update
fields are additive and read-only where appropriate. Strict OpenAPI includes the new
request/response schemas, comment ordering, activity kind and cursor parameters.
Complete JSON examples, errors, permissions, paging and throttles are in the five
feature documents, linked from API_SPECIFICATION.md and README.

New approximate shared DRF limits are configurable:
follow60/hour,interactions120/hour,comments60/hour,notifications300/hour,reads300/hour.
They supplement hard uniqueness/locking and are not a guarantee against account farms
or follow/unfollow/comment spam. Text rendering/moderation, advanced enforcement,
copyright and reporting remain M7 scope. Admin exposes read-only social metadata with
FK list optimization; no staff mutation actions bypass invariants.

## Migrations and PostgreSQL evidence

Only additive social migrations0002/0003 are introduced. No historical migration or
baseline test is edited. Existing accounts/AuthSessions/catalog/credits/playlists/media/
upload/processing/playback rows are untouched. Track Activity FK becomes nullable
solely to represent an explicit playlist target; exactly-one-target is checked.
Comment optional key uniqueness permits ordinary unkeyed posts. Offset backfill keeps
historical seconds/words unchanged. This backfill and index creation are transactional;
plan a production migration window for large existing data.

The representative M5-to-M6 upgrade test migrates back to social0001, creates existing
follow/like/repost/comment/activity plus active media version/waveform/account ledger,
AuthSession and qualified play/daily statistic rows, then applies current migrations.
It verifies original IDs/relations/text/seconds/canonical-ms/activity, session digest,
media pointers/waveform/quota and playback counters are unchanged, with no fabricated
notification backfill. Original M3 and M4 upgrade assertions also remain passing.

Concurrency tests use real PostgreSQL connections/threads for follow, like, repost and
idempotent comment creation. Each concurrent duplicate leaves one relation/comment
and one notification. Rollback tests verify both synthetic action failure and failed
notification delivery leave no orphaned source/activity. Bulk-read ownership and
read-time privacy are covered. No SQLite or mocked replacement for database integrity.

## Validation and exact commands

Final native suite: **369passed,0failed,0skipped in44.49seconds**
(317baseline +52new cases). Final hardened CI-stage container:
**369passed,0failed,0skipped in56.18seconds**, plus actual decoder preflight PASS.
Ruff,formatting(127Python files),Django/database checks,migration drift,strict OpenAPI
and git whitespace checks pass. Subsequent schema-only parameter annotations were
separately linted/formatted and strictly validated. The legacy four-query library
bound passes; the new page-size1vs9 test confirms social-summary query count does
not grow per row. No load capacity, production latency or AppArmor enforcement is
claimed from local tests; this local Docker runtime lacks AppArmor, while the inherited
GitHub profile remains configured. Remote Actions cannot be independently read because
api.github.com is blocked in this environment.

An intermediate integrated run found a transient legacy FLAC fixture invalid_media
failure alongside two real compatibility failures. No decoder code or original
assertion was changed to hide it; later full native/container runs passed every media
case. The compatibility issues were fixed in implementation: single-query summary
aggregation and keeping public user-activity track-only. No tests were skipped,
weakened or deleted and no mock replaced real decoding/streaming verification.

```sh
UV_CACHE_DIR=/workspace/.cache/uv uv run python scripts/check_backend.py
.venv/bin/python scripts/bootstrap.py
.venv/bin/python scripts/verify_media_http.py
.venv/bin/python manage.py spectacular --file /tmp/nocta-m6-final.yaml --validate --fail-on-warn
docker build --target ci --secret id=proxy_ca,src=/etc/ssl/certs/ca-certificates.crt -t nocta-m6-ci .
docker run --rm --read-only --tmpfs /tmp:mode=1777 \
  --tmpfs /app/var:uid=1000,gid=1000,mode=0700 --cap-drop ALL \
  --security-opt no-new-privileges:true \
  --security-opt seccomp="$PWD/deploy/media-worker-seccomp.json" \
  --network container:nocta-db-1 --env-file .env \
  --mount type=bind,src="$PWD/.venv/lib/python3.12/site-packages",dst=/opt/test-deps,readonly \
  -e PYTHONPATH=/opt/test-deps -e DJANGO_SETTINGS_MODULE=nocta.settings.test \
  --entrypoint /bin/sh nocta-m6-ci -ec \
  'python scripts/verify_decoder_runtime.py; python -m pytest --ds=nocta.settings.test -q -p no:cacheprovider'
git diff --check
```

The real Nginx helper passed again: actual upload → separate isolated worker → ready
draft →full GET/HEAD →exact206closed/open/suffix/sequential byte slices →416 →If-Range
→private,no-store →live-session ticket denial/revocation/expiry →explicit publish →
direct internal-route404. It creates/drops a disposable PostgreSQL DB/private storage
and removes its own container/server. Search/discovery/playback-event regression suites
remain included, confirming no social action changes validated popularity metrics.

## Remaining limits and deliberate deferrals

- Flat comments; no reply/parent/forum/tombstone structure. Historical unlinked
  activity is preserved, not fabricated into specific old comment links.
- No private-follow approvals or followers-only content grant; current privacy rules
  stay authoritative. Current source eligibility controls event/notification visibility.
- No external notification transport, WebSockets, messaging, ML ranking or frontend.
- Scoped throttles are approximate; same-day notification suppression limits repeated
  action effects but does not make coordinated multi-account abuse impossible.
- Page numbers can shift under concurrent inserts; opt-in keysets avoid replay on
  continuation, but source privacy/deletion still changes visible rows.
- Counts and legacy page counts are live database aggregates; large follow graphs and
  heavily engaged tracks may need measured projections/caching later. No load test claim.
- Activity/notification history has no automatic destructive retention; review disk/
  database growth and operational policy. No new scheduler/broker dependency.
- Migration/extension privileges, patched decoders, scoped host security policies,
  backups and production smoke checks remain deployment requirements.
- Milestone7 is not started.

## Changed files

- `.env.example`
- `README.md`
- `apps/accounts/serializers.py`
- `apps/catalog/serializers.py`
- `apps/catalog/services.py`
- `apps/social/admin.py`
- `apps/social/migrations/0002_notification_activity_comment_activity_playlist_and_more.py`
- `apps/social/migrations/0003_legacy_comment_offsets.py`
- `apps/social/models.py`
- `apps/social/notification_views.py`
- `apps/social/pagination.py`
- `apps/social/policy.py`
- `apps/social/serializers.py`
- `apps/social/services.py`
- `apps/social/summary.py`
- `apps/social/urls.py`
- `apps/social/views.py`
- `docs/ACTIVITY_FEED.md`
- `docs/API_SPECIFICATION.md`
- `docs/COMMENTS.md`
- `docs/DATABASE_DESIGN.md`
- `docs/DEVELOPMENT.md`
- `docs/DEVELOPMENT_ROADMAP.md`
- `docs/FOLLOWING.md`
- `docs/LIKES_AND_REPOSTS.md`
- `docs/MILESTONE_6_REPORT.md`
- `docs/NOTIFICATIONS.md`
- `docs/SECURITY_AND_RELIABILITY.md`
- `docs/SOCIAL_ARCHITECTURE.md`
- `nocta/settings/base.py`
- `tests/test_social_milestone.py`
