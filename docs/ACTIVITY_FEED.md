# Activity feed

Reuse Activity with explicit nullable track/playlist foreign keys and an exactly-one
target constraint. New activity source_key is unique. Comment links cascade; older
unlinked activity remains preserved. No fabricated history/backfill is created.

Intentional events: like, repost, comment (compatible legacy behavior), publish_track,
publish_playlist. Publication events are called explicitly inside successful catalog
mutation transactions, never generic post-save hooks. A public transition emits once
per object after M6; edits/retries/republishing do not duplicate it or change its event
time. Private/inactive actors or ineligible targets do not create public events.
Rollback removes both source mutations and effects. Follow graph changes are not
broadcast. No event triggers notifications automatically.

GET `/api/v1/feed/` requires a live JWT and includes eligible followed actors plus
self for compatibility. Query-time policy always excludes private/inactive actors,
private/draft/deleted/taken-down/unready tracks and private/unavailable playlists,
including self-owned sources. A public playlist event contains only playlist metadata,
not unfiltered member tracks. Unfollow removes that actor's events on the next request;
visibility/media/account changes immediately hide events. Physical source deletion
cascades rows. Soft deletion is filtered, not copied into stale rendered text.

GET `users/{username}/activity/` remains public, active-public-profile, track-only for
legacy compatibility. Optional kind=like/repost/comment/publish_track supports public
repost browsing. Playlist-publication activity is in the personalized feed. All rows
contain original track ID/owner, actor ID/name, kind, target title and creation date.
No private media/storage/session values are included.

Default Page pagination is retained with chronological created_at DESC, UUID DESC.
Opt into `?pagination=cursor&page_size=20`: count=null, previous=null, next carries a
signed24hour cursor bound to requester and path. A timestamp+UUID keyset handles equal
times and excludes newly arriving events ahead of the cursor without repeats. Page
size<=100; malformed/expired/cross-user/path cursor400. There is no frozen historical
snapshot: subsequent privacy/deletion changes can remove rows. Cursor is integrity
protection, not a reusable authentication credential.

Fan-out-on-read uses actor/time/UUID index and Follow's unique follower/followee index,
with SQL live-target predicates and LIMIT pagination. No full followed-account event
list is materialized in Python. No Redis, queue or fan-out delivery table is needed.
No load capacity claim is made. Shared NOCTA_RATE_SOCIAL_READ(default300/hour).
