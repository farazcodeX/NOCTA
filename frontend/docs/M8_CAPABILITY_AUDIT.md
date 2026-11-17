# M8 capability audit — before implementation

Baseline: clean `c6c8d11` main merges PR #23 including approved M7 design commit
`0d7fc4d`. M8 branches from that verified main; no merge/reset/rebase. Current
palette, capsule geometry, shared materials, player and M7 screenshots are fixed
product references. The design-language document lives at
`docs/APPLE_DESIGN_LANGUAGE.md` (not the frontend path named in the brief).

## Actual backend inventory

`apps/social/models.py`, services, policy, serializers, notification_views and
urls already implement persistent recipient/actor notifications, unique event
keys, no-self/target constraints, recipient-time index, cascade references, JWT,
private/no-store responses, moderation/privacy filtering and permission checks.
DRF uses page-number pagination (20 default, max 100). Current list is newest
created_at/id first. Single read, owned dismiss, unread count and atomic bulk
read of up to 100 specified IDs already exist. Foreign IDs cause 404 for bulk,
not partial success. Queries eager-load actor/track/comment.

| Type                               | Event / record / recipient                                                                 | Query / endpoint / required work                                                                                                             |
| ---------------------------------- | ------------------------------------------------------------------------------------------ | -------------------------------------------------------------------------------------------------------------------------------------------- |
| Follow                             | Follow service creates Notification for followee; actual actor known                       | Existing notification list/count/read; retain current-relationship and actor visibility policy                                               |
| Like                               | Like service records Activity and Notification for track owner                             | Existing list; track must remain public/playable and interaction present                                                                     |
| Comment                            | Comment service records Activity and Notification for track owner                          | Existing list; comment FK available; expose target title/art and comment offset for navigation                                               |
| Reply                              | No reply/parent relationship on Comment                                                    | Not implemented; no invented event or endpoint                                                                                               |
| Repost                             | Repost service records Activity and Notification for owner                                 | Existing list; retain moderation and undo visibility                                                                                         |
| Playlist interaction               | No like/comment/follow interaction model for playlists                                     | Not implemented; publication is a separate supported event                                                                                   |
| Followed artist publishes track    | Transactional publication service records unique Activity; owner actor and followers known | Add persistent fanout from newly created Activity; extend Notification kind/constraint; preserve public policy and current follow visibility |
| Followed artist publishes playlist | Existing unique publication Activity and public playlist policy                            | Same justified extension with playlist FK; no inferred events from frontend arrays                                                           |
| Other artist activity              | Existing following Activity feed already covers likes/reposts/comments                     | Reuse Following page rather than duplicating every feed event as an alert                                                                    |
| System/promotion                   | No genuine required producer                                                               | No artificial alerts                                                                                                                         |

## Gaps to implement

Add presentation fields to the existing serializer from eager-loaded relations:
actor display name/avatar, target title/artwork, playlist reference and comment
offset. Never serialize email, credentials, private biographies or comment bodies.
Extend the existing model for publication events and add a recipient/unread index.
Add server filters (read status and social/music category), validate their values,
and add an ownership-scoped mark-all-read operation with a timestamp cutoff so
new concurrent arrivals remain unread. List/count/mark-all share visibility policy;
filters only select this already-authorized set. Existing ID-bulk stays compatible.
Regenerate strict OpenAPI, inventory and frontend operations from actual views.

No WebSocket/SSE/browser-push delivery or notification counter subscription exists.
Reuse TanStack Query for a 60-second foreground-only count poll, window-focus
refresh and cache invalidation after confirmed reads. Pause while hidden/offline,
never poll anonymously or in a later session scope. The visible center refreshes
on count updates and focus; this is polling, not real time. No new service needed.

Publication fanout uses bounded batch inserts within the existing transaction,
unique activity/recipient keys, and no historical backfill. This adds O(followers)
write cost; very large audiences may later require durable asynchronous delivery.
Deletes cascade; private/inactive/restricted/undone targets are omitted by policy.
A stale row can return 404; the frontend must refresh and explain unavailability.

## Frontend integration decisions

Protected `/notifications` uses existing router, memory-only auth, scoped query
keys and existing Action/Cover/Notice/CollectionState. Preserve the exact capsule
size by placing its notifications link in the existing settings popover and a
restrained unread indicator on that existing trigger. No extra horizontal slot,
sidebar, bottom tabs or global redesign. The dedicated page uses compact flat
rows and query-param filters. Opening unread rows confirms read before internal
navigation; no audio owner is mounted/replaced. Mark read can also be explicit.
