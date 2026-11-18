# M9 capability audit — before implementation

Baseline: clean main `96f2102` merges M8 PR #24 and correction `3b21338`.
Branch `feat/frontend-m9-creator-studio` starts at that verified main. No merge,
reset or rebase. Reviewed approved M7/M8 reports, API/design/release audits,
root design language, frontend README, actual screenshots, audio upload/processing,
tracks/library, database/enforcement/React integration docs and Django source.

## Existing authoritative operations

All paths under /api/v1; existing auth client uses JWT and serialized refresh,
memory-only credentials, trusted-origin validation and normalized error envelopes.
Catalog private/no-store; owner lists are filtered before count/pagination.

| Capability         | Existing operation / request → response                                                                        | Permission / errors / implementation                                                                                                                 |
| ------------------ | -------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------- |
| List owned tracks  | GET me/tracks/; me_tracks_list; page/page_size/status/visibility/search/ordering → Page Track                  | Authenticated, fixed owner predicate; 400 invalid filters, 404 bad page; no Studio UI                                                                |
| Create             | POST tracks/; tracks_create; title, description, genre, tags, artists, visibility/status/artwork → Track       | Active verified creator; upload/suspension restrictions; default private draft; no creator form                                                      |
| Read/update/delete | GET/PATCH/DELETE tracks/{id}/; tracks_retrieve/tracks_partial_update/tracks_destroy                            | Read policy plus owner mutation checks, taken-down/soft-delete/evidence holds; delete soft-deletes and compacts playlist membership; no owner editor |
| Publish/unpublish  | POST tracks/{id}/publication/; tracks_publication_create; status draft/published → Track                       | Verified active owner, ready audio for publish; visibility separate; public publication calls existing social producer                               |
| Artwork            | Multipart tracks_create/tracks_partial_update with artwork file                                                | JPEG/PNG/WebP <=5 MiB and <=16M pixels; no automatic extraction; existing protected Cover/image policy reused                                        |
| Initiate           | POST tracks/{id}/uploads/; tracks_uploads_create; expected_bytes, optional real sha256, replace → UploadStatus | Active verified owner; Idempotency-Key; size/quota/pending 400, conflict 409, permissions 403/404                                                    |
| Transfer           | PUT uploads/{id}/content/; uploads_content_update; multipart file → UploadStatus                               | Whole-file, initialized only; server computes size/signature/hash; invalid/interrupted transfer cancels and releases reservation                     |
| Complete           | POST uploads/{id}/complete/; uploads_complete_create; no body → 202 UploadStatus                               | Idempotent after completion; uploaded/valid session only; 202 is queued, never ready                                                                 |
| Status             | GET uploads/{id}/; uploads_retrieve → UploadStatus + safe version DTO                                          | Owner only, 404 foreign; states initialized/receiving/uploaded/queued/processing/ready/failed/rejected/cancelled/expired; no keys/raw decoder stderr |
| Cancel             | DELETE uploads/{id}/; uploads_destroy → 204                                                                    | Eligible incomplete/candidate work; active ready 409; worker fenced and quota released                                                               |
| Retry              | POST uploads/{id}/retry/; uploads_retry_create → 202                                                           | Transient failed only, max three explicit retries; pending limits enforced; no retries for rejected media                                            |
| Replace            | Initiate with replace:true, same lifecycle                                                                     | Existing ready asset remains active; worker atomically activates candidate only on success; frontend must not switch audio itself                    |
| Private audition   | Existing playback-ticket/stream/waveform operations                                                            | Owner-authorized existing M5 player; no new audio element                                                                                            |
| Identity/quota     | me_retrieve → verified, used_bytes, quota_bytes, profile                                                       | Authenticated, includes reservations/retained versions; not simply free upload capacity                                                              |
| Restrictions       | me_restrictions_list, me_content_restrictions_list                                                             | Owned safe kind/target/timing, not internal reasons; server remains authoritative for races/403                                                      |
| Credits lookup     | discovery_artists_list (paginated) and search_list(q,type=artist)                                              | Actual public identities/UUIDs; attribution never grants ownership                                                                                   |

Track metadata constraints: title 1–200, description <=10000, canonical genre <=80,
<=20 tags of <=40 chars, <=20 distinct visible/active artist IDs. Owner, IDs,
moderation flags, timestamps, audio state and counters are server-controlled.
Original limits are settings-driven (100 MiB/3600s defaults), quota account-driven,
not frontend constants. Initiation/status/content/cancel share 30/hour default;
complete/retry independent 30/hour. Retry-After must gate polling/actions.

## Necessary additive gaps

1. No owner upload-session collection exists: knowing only GET-by-ID prevents
   recovery after reload/sign-in. Add authenticated paginated me/uploads/ with
   owner fixed server-side, track/state filters, safe track title and retry hints.
2. No public-to-creator configuration DTO exists. Add authenticated read-only
   me/upload-settings/ exposing actual configured audio limits/pending limits and
   the existing artwork bounds; never expose deployment secrets or storage paths.
3. UploadStatus lacks retries/remaining retry eligibility. Add safe derived fields
   backed by the existing retry bound; do not infer retryability from raw errors.
4. My Tracks lacks audio-state filtering. Add a narrow typed filter over actual
   active AudioAsset state; label replacement candidates separately in upload
   activity rather than calling the active ready version broken.
5. Existing fetch transport cannot measure transfer progress. Extend its send
   mechanism with a fetch-compatible XHR multipart path, behind the same generated
   operation/origin/auth/refresh/error handling. No second API/auth client.

No changes to decoder, queue, quota ledger, storage, publication/ownership rules,
player or notification producer. No schema migration anticipated. Existing worker
sandbox preflight must pass to claim real-ready/replacement decoding success.
If this runtime blocks it, retain the failing security gate and report that gap.

## Frontend plan

Protected Studio overview, My Tracks and owner track editor/new-draft pages;
contextual Account entry, unchanged navigation capsule. Shared Cover/Action/
CollectionState/Notice/SurfaceDialog/M5 controls. Session-scoped queries, narrow
invalidation, conservative 15/30/60/120/240/300-second status backoff, pause hidden/
offline, Retry-After, terminal stop. File data and IDs remain in memory only;
authenticated session list provides honest recovery, not fake resumed transfer.
Confirmation for delete and publication; separate visibility/status. Artwork uses
actual object-URL previews with cleanup. No invented analytics or production data.

## Implementation follow-up

The native decoder preflight encountered the historical read-only UID-map issue.
The supported CI Docker image successfully ran the unchanged secured decoder
preflight and all 461 backend tests, including sandbox, quota, replacement and
moderation coverage. Real creator integration uses that image with an isolated
PostgreSQL database, private media volume and actual process_audio worker. No
security gate was skipped or relaxed. See M9_REPORT/M9_RELEASE_AUDIT for final
browser and release evidence.
