# M8 API mapping

Canonical source: `docs/openapi.json`, regenerated with strict drf-spectacular
validation, then `scripts/export_api_reference.py` and frontend
`npm run contract:update`. Operation names come from generated operations.json.
JWT/refresh remain the existing memory-only client; all notification responses
are private/no-store. No recipient selector is accepted.

| Operation                           | Method/path                             | UI / authorization                                                                                                                                              |
| ----------------------------------- | --------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| notifications_list                  | GET /api/v1/notifications/              | Owned visible notifications, newest created_at/id; page/page_size; server status=all/unread/read and category=all/social/music                                  |
| notifications_unread_count_retrieve | GET /api/v1/notifications/unread-count/ | Owned visible unread count and server as_of cutoff; navigation and center share one query                                                                       |
| notifications_create                | POST /api/v1/notifications/{id}/        | Idempotent read; empty body; return confirmed owned row                                                                                                         |
| notifications_read_all_create       | POST /api/v1/notifications/read-all/    | Added operation; JSON before server timestamp; marks authorized visible unread rows through cutoff, regardless of current UI filter; later arrivals stay unread |
| notifications_retrieve              | GET /api/v1/notifications/{id}/         | Existing owned row detail; 404 for foreign, dismissed or no-longer-visible records                                                                              |
| notifications_read_create           | POST /api/v1/notifications/read/        | Existing atomic ID-bulk read, 1–100 IDs; retained compatibility, not used for mark-all                                                                          |
| notifications_destroy               | DELETE /api/v1/notifications/{id}/      | Existing owned dismissal; retained, used for isolated test cleanup; no new dismiss UI                                                                           |
| comments_retrieve                   | GET /api/v1/comments/{id}/              | Existing visibility-filtered comment details for deep-linked comment; removed/forbidden targets show unavailability                                             |

The serializer keeps existing actor ID/username/kind/track/comment/read_at/created_at
and adds actor_display_name, actor_avatar_url, target_title, artwork_url, playlist
and nullable comment_offset_ms. No per-row fetch for actor/artwork/target metadata.
Public media URLs use existing policy-backed image endpoints.

Destinations use React Router: follow → encoded actor profile; track interaction
or publication → existing track page; comment → track with comment query and
Conversation anchor, with an explicit linked-comment section; playlist publication
→ existing playlist page. The existing PlayerProvider remains mounted.

Read-all uses the unread counter's server cutoff rather than client time or the
first row of a filtered collection. The backend clamps future cutoffs to server
now. Individual reads are idempotent and in-flight UI requests are locked. A 404
refreshes policy-filtered collections and explains unavailability. No client
optimistic read/count decrement is represented as a confirmed write.
