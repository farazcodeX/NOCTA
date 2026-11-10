# In-app notifications

Notifications are direct transactional database deliveries for follow, like, repost
and comment. They have recipient/actor FKs, optional explicit track/comment targets,
kind, created_at/read_at/dismissed and an internal unique event_key. Constraints
reject self-notifications and invalid target/type shapes. No copied message text,
credentials, private email or notification delivery tokens exist. Only the relevant
track owner or follow target receives a row; no bulk audience fan-out. No history is
fabricated for existing actions. Replies/follow approvals are not implemented because
those source features are deliberately absent.

Source action, activity and notification commit together. Duplicate PUT/comment-key
retries do not duplicate delivery. An actor/type/recipient/target/UTCday key suppresses
unlike/refollow cycles; same-day reactivation keeps old read/dismiss state. There is
no promise of exactly-once external delivery; delivery is the transactional row.

Read-time filtering hides inactive/private actors and unavailable/private targets.
For follow/like/repost the underlying association must still exist. Undo hides the
row; redo can make that existing row visible again. Comment deletion or physical
track deletion cascades; account deletion cascades notifications. Dismissed rows
remain suppressed. No unrestricted recipient/actor ID selector is accepted.

| Method | Path under /api/v1/ | Request / response |
|---|---|---|
| GET | notifications/ | Page<Notification>, newest first |
| GET | notifications/unread-count/ | {count:2}, visible unread rows |
| GET | notifications/{id}/ | visible owned notification |
| POST | notifications/{id}/ | empty body; idempotently set read_at, return notification |
| DELETE | notifications/{id}/ |204; dismiss owned row, including hidden target rows |
| POST | notifications/read/ | {ids:[UUID,...]}, max100; atomic {count:updated} |

Every operation requires live JWT, recipient ownership, and shared
NOCTA_RATE_SOCIAL_NOTIFICATION(default300/hour). Unknown/cross-account/hidden IDs404;
invalid payload400; bad/revoked credentials401; throttle429. Bulk read validates all
IDs before updating, so mixed-recipient requests have no partial effects. List and
unread-count exclude dismissed/read-hidden rows consistently. Read timestamps are
server controlled and set only once. Responses use private,no-store.

Example notification:
```json
{"id":"6e105ff2-afba-4c5b-8188-e2c7ec42745b","actor":"0e6ff8ef-a8ab-4f16-a373-28b6ee168b68","actor_name":"listener","kind":"like","track":"c4e392d5-b0ee-4d68-bf50-513bf4688358","comment":null,"created_at":"2026-11-10T08:00:00Z","read_at":null}
```

REST polling is the delivery mechanism; no email, push, SMS or WebSocket is added.
A recipient/time/UUID index supports ordered reads. Staff can inspect read-only
metadata; ordinary users cannot edit counters, recipients or actors. This milestone
does not impose a destructive retention policy on historical activity/notifications;
operators must plan storage growth and a separate reviewed retention policy.
