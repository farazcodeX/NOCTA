# M6 API mapping

Audited against `docs/openapi.json`, catalog serializers/views/services/policy and
social summary/MyLikes. All paths below are relative to `/api/v1/` and use the
existing operation client, including serialized JWT refresh. No new endpoints.

| Operations                               | Request / response                                                                    | Authorization                           |
| ---------------------------------------- | ------------------------------------------------------------------------------------- | --------------------------------------- |
| me_likes_list                            | GET me/likes/, page/page_size; Page<Track>                                            | Current user                            |
| tracks_like_update / tracks_like_destroy | PUT / DELETE tracks/{id}/like/, no body; 204                                          | Existing social policy                  |
| me_playlists_list                        | GET me/playlists/, Page<Playlist>                                                     | Owned collections only                  |
| playlists_list                           | GET playlists/, Page<Playlist>                                                        | Visible public/owned/editor collections |
| playlists_create                         | POST playlists/, title, description, visibility, optional multipart artwork; Playlist | Active user; server assigns owner       |
| playlists_retrieve                       | GET playlists/{id}/; Playlist                                                         | Public viewer or owner/editor           |
| playlists_partial_update                 | PATCH same; changed metadata only; Playlist                                           | Owner                                   |
| playlists_destroy                        | DELETE same; 204                                                                      | Owner; soft deletion, tracks survive    |
| playlists_items_list                     | GET playlists/{id}/items/; Page<{id,track,title,position,created_at}>                 | Parent/track policy                     |
| playlists_items_create                   | POST same; {revision,track,position?}; {revision}                                     | Owner/editor                            |
| playlists_items_partial_update           | PATCH same; {revision,track,position}; {revision}                                     | Owner/editor                            |
| playlists_items_destroy                  | DELETE same, JSON body {revision,track}; {revision}                                   | Owner/editor                            |
| tracks_retrieve                          | GET tracks/{id}/; Track, including social.liked                                       | Track visibility                        |

`playlists_artwork_retrieve` uses GET playlists/{id}/artwork/ and returns a raster image under the parent visibility policy (404 when absent). The client authenticates private artwork as a blob.

Title is required, maximum 200 characters; description maximum 10000. Visibility
is public/private. Artwork: JPEG/PNG/WebP, maximum 5 MiB and 16 million pixels,
validated by the backend. Unchanged metadata is omitted from PATCH. There is no
fabricated track count or client-supplied owner. Playlist tracks is the complete
visible ordered UUID array. Item positions/counts describe only visible tracks.

`social.liked` is boolean for authenticated readers and null anonymously; there
is no `is_liked`. Likes are refetched after writes, rather than assumed successful.
Playlist artwork uses same-origin Cover for public images and authenticated image blobs for private images, with object URL cleanup; credentials never enter image URLs.

## Necessary additive contract change

The previous Playlist serializer had no collaborator or permission information.
That blocked safe editor controls: public visibility does not imply edit rights.
M6 adds read-only `can_edit_items`, derived from authenticated active owner/editor
membership, active owner, and undeleted/non-taken-down parent. Editor membership
uses a correlated Exists annotation, avoiding list N+1 queries and exposing no
collaborator identities. Backend services still recheck all moderation and
permissions under locks; this flag is a UI capability hint, never authorization.
Schema and operation fingerprint were regenerated. No schema migration, write
policy change, new dependency or collaboration-management UI.

## Revision, errors and cache

Item writes carry the revision from current authoritative detail. Incremental
writes preserve hidden memberships. No whole-order PUT is used. Writes are not
optimistic and are not retried automatically. A 409 invalidates/refetches detail
and items; explicit feedback asks the user to review the changed order before a
new action. Remove/move buttons are disabled during mutations and refetches.

400 displays safe field validation; 403 reports permission denial; 404 is
unavailable; 429 asks the user to wait. Network/5xx failures never show success.
Deletion needs explicit confirmation. Metadata edits do not require item revision.

Keys: `['library',sessionScope,operation,idOrMe]` for paginated collections and
`['library',sessionScope,'playlist',id]` for detail. Mutations invalidate the
current library scope, discovery and track-detail caches. Session transitions
cancel and clear the shared cache; keyed feature roots discard form/mutation state.
Late mutation completion cannot navigate a subsequent account. Pagination follows
the existing trusted-origin/path validation, page size 20, explicit Load more.
The picker filters visible playlist pages by can_edit_items; it may require Load
more to find an editor collection among public results.

M5 remains the sole audio owner. Library tracks reuse PlayTrack/QueueTrack;
playlist playback resolves the authorized ordered UUIDs and enqueues them through
M5. M5's existing 100-track queue limit, ticket throttle/renewal and browser
limitations remain; playlists beyond 100 tracks cannot all fit in the player queue.
