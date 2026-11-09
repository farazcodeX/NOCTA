# Tracks and personal library — implemented Milestone 3

M3 builds on `5208583`; existing Django/User/JWT infrastructure and media/social applications remain. No upload session, decoder, transcoder, waveform, stream or object-storage capability was added. The preexisting media code remains for regression compatibility; this milestone only consumes the existing AudioAsset readiness metadata.

## Model and lifecycle

Track retains UUID, owner FK, title<=200, description<=10000, genre<=80, bounded JSON tag list, artists M2M User, optional artwork, visibility private/public, status draft/published, taken_down/deleted and created/updated timestamps. New nullable `published_at` records **first successful publication**, is read-only, and remains after unpublish/republish. No extra archived state or playback placeholder was invented. Duration/audio_state are read-only projections of an existing AudioAsset, null when absent; creating metadata never creates an asset or makes audio playable.

Verified active creators can create private draft metadata, retaining the established verification rule. Ordinary authenticated-but-unverified accounts cannot create tracks (the baseline rule remains403). Publication via PATCH/PUT or the new publication action requires an owned, nondeleted, nonmoderated track, verified active owner and existing AudioAsset.state=ready. Creating directly as published is rejected400 because it has no associated ready asset. Unpublishing needs no ready asset. Editing a published record rechecks readiness; unpublish first if the media is unavailable. Publication checks serialize against metadata/media changes; file validation/delivery availability remains the media pipeline's responsibility.

The shared read policy returns public tracks only when public+published+ready, active owner, not taken down and not deleted. Owner may inspect own draft/private/moderated metadata; moderation blocks edits and playback through existing policies. Soft-deleted records are absent even to owner. Legacy published records with missing/unready assets are preserved in the database but hidden from public reads. This privacy/readiness narrowing intentionally changes old metadata-only publication behavior.

`catalog.0003_track_published_at_and_more` backfills existing published rows from created_at because no publication time was historically recorded; this is an **approximation**, not a reconstructed event. No status, owner, artist, genre/tag or playlist row is rewritten. New indexes `(owner,-created_at,id)` support own-library ordering; new DB CHECKs reject empty titles and invalid status/visibility. Whitespace stripping, lengths and tag/credit validation remain serializer/service responsibilities. Cross-table media readiness is a locked service invariant, not a PostgreSQL CHECK.

## Ownership and artist attribution

Owner is immutable through API input and exclusively controls track metadata/publication/deletion. Artist attribution remains a normalized M2M relation to existing User accounts; it does not grant edit rights or private-track access. At most20 distinct active artists are accepted. Another account's private profile cannot be newly credited; self-credit remains allowed. Existing credits become hidden in responses when their account turns private/inactive, unless the private account is the caller. No profile/email data is embedded in credits.

A richer TrackCredit entity with roles, unclaimed names and claim/consent flow remains deferred as in the M0 blueprint. Reusing the current normalized relation avoids duplicating User/Profile identity or migrating credit ownership prematurely. Editing credits never transfers the track owner.

## Metadata and taxonomy

Title is stripped/nonempty. Genre is stripped and casefolded, <=80 characters after normalization. Genre is a free-form label, not an invented controlled taxonomy. Tags remain the documented initial JSON array: <=20 nonempty strings, <=40 characters before/after normalization, stripped/lowercased/deduplicated/sorted. They are simple labels, not serialized relational IDs. A normalized Genre/Tag catalog is deferred until there is a defined vocabulary/editorial requirement. Filters are bounded/typed and do not implement a full-text engine or recommendations.

`owner`, IDs, publication timestamp, moderation/deletion flags, duration and processing fields are not client-assignable. Existing read-only/unknown fields are ignored for compatibility, and no arbitrary file path/URL is accepted as artwork. The existing bounded JPEG/PNG/WebP multipart artwork validator and private serving are retained; no new large-file infrastructure or remote fetch is added.

## API inventory

Paths relative to `/api/v1/`; U=active session, O=owner, V=verified U. Error envelope remains `{error:{code,message,details}}`; malformed400, unauthenticated401, forbidden403, invisible/missing404, unsupported405. Ordinary staff do not bypass ownership; admin review/moderation permissions are separate.

| Method | Path | Permission / request | Success and relevant errors |
|---|---|---|---|
| GET | tracks/ | Public visible tracks plus authorized own records; filters below |200 Page<Track>; hidden rows excluded before count/pagination |
| POST | tracks/ | V; title required, optional description/genre/tags/artists/visibility/status/artwork |201 Track; published-without-ready400, invalid metadata400, unverified403 |
| GET | tracks/{id}/ | Authorized visible record |200 Track; private/draft/deleted unauthorized404 |
| PATCH | tracks/{id}/ | O; writable metadata subset |200 Track; foreign owner403, moderated403, unready publish400 |
| PUT | tracks/{id}/ | O; title plus writable metadata |200 Track; same checks as PATCH |
| DELETE | tracks/{id}/ | O |204 soft delete; invisible404; compacts affected playlists and bumps revisions |
| POST | tracks/{id}/publication/ | O; `{status:"draft" or "published"}` |200 Track; no media-ready400, unverified403 |
| GET | me/tracks/ | U; authenticated owner fixed server-side |200 Page<Track>; another owner filter only narrows to empty, never switches identity |
| GET | users/{username}/tracks/ | Public active profile or self |200 visible owned tracks; private/inactive profile404 for others |
| GET | tracks/{id}/artwork/ | Same parent visibility, existing image policy |200 image; absent/hidden/moderated404 |
| HEAD | tracks/{id}/artwork/ | Same policy |Headers without body |

Track filters: owner UUID, artists UUID, status draft/published, visibility public/private, genre case-insensitive canonical label, tag normalized label. Malformed UUID/enums return400; valid nonexistent/inaccessible IDs return empty lists. Existing bounded `search`, allowlisted ordering created_at/title/published_at and pagination20/max100 remain. This is metadata filtering, not Milestone5 search work. Adding `owner={someone_else}` to me/tracks cannot widen its owner predicate.

Profile privacy is separate from explicitly public track visibility: `/users/{username}/tracks/` hides private profiles from others, while a track explicitly public+published+ready remains accessible at its own URL/global listing. Credited-artist filtering similarly cannot grant private content. Public profile routes never expose email/quota/session data.

Catalog/own-library responses have `Cache-Control: private, no-store` to avoid caching permission-sensitive snapshots. Existing fields remain; published_at is an additive response field. A list never fabricates duration, waveform, playback URL or an audio asset.

## Examples

Create a draft:

```json
{"title":"Night recording","description":"Original session","genre":"Ambient","tags":["Night","night"],"artists":[],"visibility":"private","status":"draft"}
```

Representative selected response fields (full response also includes owner/descriptive metadata/timestamps):

```json
{"id":"cbf4a3bc-f84f-44d8-af59-e174ea7383cf","title":"Night recording","genre":"ambient","tags":["night"],"visibility":"private","status":"draft","duration":null,"audio_state":null,"published_at":null}
```

POST publication or PATCH status to published before media exists returns400 with field-level status details:

```json
{"error":{"code":"invalid","message":"Request failed","details":{"status":"Publishing requires a ready audio asset"}}}
```

Once an existing pipeline has supplied ready metadata, `POST tracks/{id}/publication/` with `{"status":"published"}` succeeds; this document does not claim that M3 implements that pipeline. `{"status":"draft"}` unpublishes, retaining first published_at.

## Integrity, deletion and review

Services lock actor User, then relevant Track UUIDs in sorted order, then Playlist UUIDs in sorted order. PostgreSQL FOR NO KEY UPDATE serializes metadata changes without blocking deferred FK existence checks; primary keys are never mutated. Public/read policies are rechecked at mutation time and at subsequent reads. Direct ORM writes outside these services do not obtain the API's readiness/normalization guarantees.

Soft-deleting a track removes its memberships from all affected playlists, preserves surviving membership UUID/addition dates, compacts positions and increments parent revisions. Surviving FKs are not reinserted during deletion: positions shift to a disjoint positive range then densely update; extreme historical int32 positions use safe ascending downward updates. Existing audio-deletion/garbage-queue behavior is retained, not extended. Deleting a playlist never deletes tracks. Account erasure/retention still belongs to approved account/legal policy.

Admin exposes ownership, state, readiness metadata, moderation/deletion and publication time for review with filters/search. Catalog admin is deliberately read-only: service/API writes and audited moderation prevent bypassing publication/order invariants. No admin staff privilege is granted automatically. Tests measure bounded reads and race outcomes, not production load or file availability.
