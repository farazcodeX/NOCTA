# Playlists and ordered membership — implemented Milestone 3

Playlist keeps UUID, immutable owner, title<=200, description<=10000, optional artwork, public/private visibility, collaborators M2M, revision, created/updated timestamps and soft-deletion/moderation flags. PlaylistItem is the existing relational through model, not a text/JSON ID list: UUID, playlist FK, track FK, position and created_at addition timestamp. Unique(playlist,track) forbids duplicates; unique(playlist,position) forbids position collisions; positive integer column enforces nonnegative stored positions. Playlist has no separate publication state, so no fabricated publication timestamp was added.

## Roles and privacy

- Owner manages metadata, visibility, collaborators, membership/order and deletion.
- Collaborators are normalized editor memberships in the existing User M2M. They may edit items/order, not title/privacy/owner/collaborators or delete the playlist. There is one meaningful editor role; owner is a separate FK, viewer comes from visibility. No cosmetic role rows or extra subsystem.
- Ordinary viewers can read public active-owner, nonmoderated, undeleted playlists. A private playlist is visible only to owner/editor. Authentication/status are inherited from the M2 session system.
- Playlist permission never grants permission to a private/draft track. Every read filters its tracks using the track policy before pagination/counts. Public/other-editor responses omit inaccessible UUIDs, titles and metadata, even if the owner organized private tracks in the playlist. Hidden credits are filtered separately.
- Item GET exposes **dense visible positions**, not stored gaps that reveal hidden membership counts. Owners see their authorized set; editors/viewers may see less. Incremental positions are interpreted relative to the editor's visible subset.

Public playlists may legitimately be empty or contain owner-only tracks that anonymous readers cannot see. Public parent visibility does not publish those tracks. Owner may organize own private/draft metadata; editors cannot add another owner's private/draft track or bypass readiness on public content. Deactivated users fail authentication; suspended owners' public content is suppressed. Moderation blocks ordinary metadata/item writes; deletion policy remains soft deletion.

## API inventory

Prefix `/api/v1/`. All catalog responses are private,no-store. Pagination shape `{count,next,previous,results}`, default20/max100. Error envelope matches previous milestones. Paths and request shapes below are implemented.

| Method | Path | Permission / request | Success / errors |
|---|---|---|---|
| GET | playlists/ | Visible playlists; search,ordering,owner UUID,visibility,page |200 Page<Playlist>; visibility filtered before counts |
| POST | playlists/ | Active U; title required, optional description/visibility/artwork |201 Playlist; invalid400, unauthenticated401; owner derived from caller |
| GET | playlists/{id}/ | Owner/editor or public viewer |200 Playlist incl ordered visible track UUIDs; hidden/deleted404 |
| PATCH | playlists/{id}/ | Owner; writable subset |200 Playlist; editor/viewer403, moderated403 |
| PUT | playlists/{id}/ | Owner; title/writable metadata |200 Playlist; same ownership checks |
| DELETE | playlists/{id}/ | Owner |204 soft delete; tracks survive; repeat404 |
| GET | me/playlists/ | Active U; own playlists only |200 Page<Playlist>; another owner parameter cannot widen the queryset |
| GET | playlists/{id}/items/ | Same read policy as parent |200 Page of `{id,track,title,position,created_at}` for visible tracks only |
| PUT | playlists/{id}/items/ | Owner/editor; `{revision,tracks:[UUID,...]}` |200 `{revision:new}` replaces entire order; stale409, duplicate/invalid/inaccessible/>1000 tracks400 |
| POST | playlists/{id}/items/ | Owner/editor; `{revision,track,position?}` |200 revision; append default, insert at visible position; duplicate/range/limit400 |
| PATCH | playlists/{id}/items/ | Owner/editor; `{revision,track,position}` |200 revision; move existing visible track; missing/negative/out-of-range400 |
| DELETE | playlists/{id}/items/ | Owner/editor; `{revision,track}` JSON body |200 revision; removes only membership, not track; absent/inaccessible400 |
| PUT | playlists/{id}/collaborators/ | Owner; `{user:UUID}` active other user |204 idempotent add; invalid/self/inactive400, editor403 |
| DELETE | playlists/{id}/collaborators/ | Owner; `{user:UUID}` |204 idempotent removal; can remove an inactive editor too; unknown/self400 |
| GET | playlists/{id}/artwork/ | Parent policy; existing private image serving |200 image; absent/hidden/moderated404 |
| HEAD | playlists/{id}/artwork/ | Same policy |Headers only |
| GET | playlists/{id}/share/ | Existing visible parent metadata link |200 share metadata, no permission grant |

Existing full replacement and collaborator endpoints retain their methods, paths and payloads. PUT intentionally replaces the whole stored list: an editor who sends only their visible subset can remove hidden entries, as before. Use incremental POST/PATCH/DELETE when preserving entries outside the visible subset matters. They never require unseen track IDs or reveal hidden positions/counts. Only visible/owned tracks can be named in a mutation.

Playlist success shape retains id,owner,title,description,visibility,artwork_url,revision,tracks,created_at and adds updated_at. No client-supplied owner, revision on ordinary metadata updates, moderation/deletion flag or file key is writable. Artwork remains the existing bounded multipart JPEG/PNG/WebP image support, no remote URL fetch or new media infrastructure.

## Revision and ordering algorithm

All accepted item mutations require the current nonnegative revision and increment it exactly once, including no-op accepted full replacements. Missing/invalid revision400; stale revision409. Validate request shape before entering the transaction, then lock actor, involved tracks in UUID order, and parent playlist. Recheck visibility, editor membership, moderation/deletion/owner status, current revision and track eligibility inside the transaction. No old serializer snapshot is trusted for authorization.

Membership edits build the desired order, enforce <=1000 distinct tracks and assign stored positions0..n-1. Under the parent lock, delete/reinsert with stable existing membership UUIDs and restore original addition timestamps, avoiding transient unique-position collisions. Track FK locks have already been taken, and PostgreSQL no-key-update locks permit deferred FK existence checks without actor/parent lock cycles. A failed request rolls back revision/order together.

For incremental insertion/move, target position0..visible-length maps before the corresponding visible anchor or at the end; hidden entries retain their relative order. GET uses PostgreSQL row_number after visibility filtering and before pagination, preventing position-gap leaks. Physical stored positions remain dense even when the viewer's visible subset differs.

Track deletion locks the affected parents in UUID order, removes that track, compacts surviving positions in place and increments revisions. The next stale client receives409. Surviving membership IDs/dates remain; no remaining Track is deleted. Concurrent edits have one revision winner; tested append-vs-delete and two-owner deletion races cannot leave membership pointing to a soft-deleted track. Direct ORM changes or a separately implemented future purge process must respect the same service invariants.

## Examples

Create a private playlist:

```json
{"title":"Studio ideas","description":"Unpublished sessions","visibility":"private"}
```

Append a permitted track:

```json
{"revision":0,"track":"cbf4a3bc-f84f-44d8-af59-e174ea7383cf"}
```

200 response:

```json
{"revision":1}
```

Move it to the first visible position via PATCH:

```json
{"revision":1,"track":"cbf4a3bc-f84f-44d8-af59-e174ea7383cf","position":0}
```

Replace complete order via PUT (also handles empty list):

```json
{"revision":2,"tracks":["cbf4a3bc-f84f-44d8-af59-e174ea7383cf"]}
```

GET items example, with no hidden-membership count:

```json
{"count":1,"next":null,"previous":null,"results":[{"id":"6219c84b-b3e4-4d83-80d2-a2e7da9acb06","track":"cbf4a3bc-f84f-44d8-af59-e174ea7383cf","title":"Night recording","position":0,"created_at":"2026-11-09T12:00:00Z"}]}
```

Stale replacement returns409 in the existing error format:

```json
{"error":{"code":"error","message":"Request failed","details":{"detail":"Playlist revision changed; reload and retry"}}}
```

## Limits and administrative review

The1000-item cap bounds writes; page-size100 bounds the new item listing. Legacy Playlist response retains the full visible UUID list for compatibility, so list payload size can still grow with many large playlists. Read query counts are tested to avoid N+1; no load/soak benchmark was performed. Metadata changes do not increment item revision; item/delete operations do. Collaboration revocation is checked under the parent lock before commit.

Read-only catalog admin shows owner, visibility, revision, moderation/deletion and ordered inline memberships. It cannot bypass service rules through arbitrary inline edits or bulk deletion. Extended editorial roles, restoration, retention/purging, sharing grants for private tracks and richer credit claims remain future decisions. No audio upload, streaming, search engine, recommendation or frontend feature is introduced by M3.
