# M9 API mapping

All operation identifiers come from the strict generated OpenAPI contract (129
operations). There is one existing authenticated client and one memory session.

| Studio action               | Actual operation and request                                         | Confirmed result                                                                |
| --------------------------- | -------------------------------------------------------------------- | ------------------------------------------------------------------------------- |
| Account/quota               | `me_retrieve`                                                        | verified, used_bytes including reservations, quota_bytes                        |
| Permissions                 | paginated `me_restrictions_list`, `me_content_restrictions_list`     | safe kind/expiry/target; all pages checked; backend authoritative               |
| Limits (additive)           | `me_upload_settings_retrieve`                                        | configured audio/artwork/pending/reservation bounds                             |
| My Tracks                   | paginated `me_tracks_list`, status/audio_state filters               | server-fixed owner scope, accurate backend counts                               |
| Create                      | `tracks_create`, title/description/genre/tags/artists, private+draft | returned UUID; no optimistic invented track                                     |
| Edit                        | `tracks_partial_update`, JSON metadata                               | normalized server DTO                                                           |
| Artwork                     | same PATCH, multipart artwork                                        | separate save; explicit partial-success feedback                                |
| Artwork display             | authenticated `tracks_artwork_retrieve`, image response              | memory blob, revoked object URL; supports private drafts                        |
| Credits                     | `search_list`, q/type=artist                                         | real public identity IDs; credits grant no permissions                          |
| Recover sessions (additive) | paginated `me_uploads_list`, track/state filters                     | authenticated owner-fixed history; safe retry/cancel hints                      |
| Initiate                    | `tracks_uploads_create`, expected_bytes, replace, Idempotency-Key    | 201 initialized session, retained key across uncertain responses                |
| Transfer                    | `uploads_content_update`, PUT multipart file                         | browser XHR loaded/total, null when unknown; never guessed                      |
| Complete                    | `uploads_complete_create`                                            | 202 queued; never assumed ready                                                 |
| Poll                        | `uploads_retrieve`                                                   | confirmed session/version; stop terminal, hidden/offline pause                  |
| Retry                       | `uploads_retry_create`                                               | transient failed candidates only; 3 explicit retries maximum                    |
| Cancel                      | `uploads_destroy`                                                    | 204 confirmed cancellation; no cancel of active-ready version                   |
| Preview                     | existing M5 playback-ticket/stream/waveform                          | one persistent audio element; owner ticket for private drafts                   |
| Publish/unpublish           | `tracks_publication_create`, status=published/draft                  | existing readiness/verification/ownership policy and M8 producer                |
| Delete                      | `tracks_destroy`                                                     | server soft deletion/retention; remove affected player queue item after success |

The only new routes are read-only `/api/v1/me/uploads/` and
`/api/v1/me/upload-settings/`. UploadStatus adds track_title, retries,
retries_remaining, retry_allowed and cancel_allowed. Existing limits and three-retry
bound now have shared constants, with unchanged values. Track audio_state filter
uses the actual active AudioAsset; a failed replacement does not label old ready
audio failed. No migrations or changes to decoder, queue, storage ledger,
publication services, evidence retention or notification producers.

Default upload scope is shared 30/hour. Settings are cached per memory session;
collections are not auto-polled. One open editor polls 30/60/120/240/300 seconds
(after the initial status read), capped at 300 seconds, stopping on terminal states.
The exported delay helper starts at 15 seconds before its first request. Real
request count, not cache updates, advances backoff. 429 respects Retry-After (a
conservative hour if absent); manual retry/cancel/complete/transfer actions wait.
Complete/retry retain existing separate scopes. Test fixtures raise rates only
inside isolated integration databases; production settings are unchanged.

No localStorage, sessionStorage, IndexedDB, service-worker cache, tokens, files or
upload IDs are persisted by Studio. Reauthentication recovers server session
metadata, not file bytes. Incomplete whole-file transfer must be cancelled and
started again with a reselected file. Refresh retries once through the existing
serialized rotation; the same FormData and idempotency key survive that retry.
