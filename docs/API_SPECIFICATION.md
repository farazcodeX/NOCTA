# REST API blueprint

Current implemented catalog contracts: [tracks/library](TRACKS_AND_LIBRARY.md) and [playlists](PLAYLISTS.md). Account contracts: [account/profile API](ACCOUNT_AND_PROFILE_API.md). The original M0 tables below remain the historical baseline; implemented milestone addenda follow them.

Status: specification for review, not endpoint implementation. Baseline `afbb253` already exposes much of this inventory. **E** marks an existing route; **P** marks proposed, unimplemented routes or behavior; **L** marks later optional scope. Existing generated OpenAPI (`/api/v1/schema/`) remains the executable contract for current behavior. Differences flagged here require later changes and contract tests, not silent compatibility assumptions.

## Conventions

All table paths are relative to `/api/v1/`, have trailing slash and use UUID `{id}`, `{track}`, `{playlist}`, `{comment}`, `{report}` unless `{username}` is explicit. JSON requests/responses unless multipart/binary is specified. UTC ISO 8601 timestamps; server-generated IDs, owner, quota, moderation and timestamps cannot be client-assigned. Unknown/immutable fields should be rejected in the proposed contract; current DRF behavior needs audit.

Authentication/permission notation: **A** anonymous or authenticated reads through visible querysets; **U** active bearer-JWT account; **V** U plus email verification; **O** active resource owner (V when uploading/publishing); **C** owner or playlist collaborator for item edits only; **S** staff with explicit moderation rights (current resolve checks is_staff); **R** reporter or staff. **T** playback ticket scoped to one track, only on streaming. A credited artist is not O. Private/draft reads are owner-only, except playlist metadata shared with its collaborators. Takedown prevents playback even by owner. Invisible objects return 404; visible but prohibited actions return 403; invalid/missing bearer credentials return 401 when authentication is required. Do not return different private-resource existence errors through related routes.

Default errors for every JSON endpoint: 400 invalid shape/fields, 401 invalid credential, 403 forbidden, 404 inaccessible/missing resource, 405 unsupported method, 429 throttle, 500 generic internal error without sensitive detail. The error column adds endpoint-specific cases. Proposed ingress 413 size errors may be non-JSON; schema clients must handle this. Database unavailability is operational 503 where handled, not a user validation error. 204 has no body.

List shape `Page<T>`: `{count, next, previous, results:[T]}`; page size 20, requested `page_size` capped at 100. `page`, bounded `search` <=200 chars, allowlisted `ordering` and documented filters only. Proposed future cursor pagination requires an explicit compatibility decision. Empty lists return 200 with zero results, not 404. Visibility filtering must precede pagination and counts. Errors currently use `{error:{code,message,details}}`; `details` may be field mapping or list and message may be generic. Do not require a field error to appear in message.

## Named request and response shapes

These names are used by endpoint rows to specify payloads; no body means no request JSON required.

| Shape | Fields |
|---|---|
| Registration | username, email, password (write-only <=128; Django validators); response `{id,username,email}` |
| Profile | id, username, first_name, last_name, biography, private, profile_url, avatar_url; excludes email/verification/quota |
| Me | Profile + email, verified, quota_bytes, used_bytes (read-only); write first_name,last_name,biography,private and multipart avatar only |
| TokenPair | access, refresh (JWT strings); refresh response can rotate both; access lifetime currently 10 min, refresh 7 days |
| Accepted | `{detail:"If eligible, an email has been sent."}` for account-enumeration resistance |
| Track | id, owner UUID, title <=200, description <=10000, genre <=80, tags <=20 strings each <=40, artists UUID array, artwork_url, visibility public/private, status draft/published, duration nullable, audio_state nullable, taken_down, created_at, updated_at |
| TrackWrite | title required on create; description, genre, tags, artists, visibility, status optional; multipart artwork JPEG/PNG/WebP <=5 MiB and <=16 MP; only listed writable fields |
| Audio | id, state queued/processing/ready/failed, duration, codec, sample_rate, original_bytes; never original/playback storage key |
| Playlist | id, owner, title, description, visibility, artwork_url, revision, tracks UUID array (only visible tracks), created_at |
| PlaylistWrite | title required on create, description, visibility, optional multipart artwork under image limits |
| ItemsWrite | `{revision:nonnegative integer,tracks:[UUID,...]}`; unique IDs, max1000, each visible to editor; exact array order authoritative |
| Comment | id, user UUID, body<=2000 nonempty, timestamp nullable finite seconds within known duration, created_at; write body and timestamp only |
| Activity | id, actor UUID, track UUID, kind like/repost/comment, created_at |
| Share | id, title, api_url, visibility; no permission grant, no storage URL |
| Report | id, track/playlist/account nullable UUIDs (exactly one target), reason abuse/copyright/other, details<=10000, contact_email, rights_statement<=10000, status, created_at |
| Notification P | id, type, actor public summary nullable, authorized resource reference nullable, created_at, read_at; no hidden-content snapshot |
| UploadSession P | id, track UUID, state, expires_at, reserved_bytes; initiate response adds upload_url and required_headers; never provider credential |

## Accounts and profiles

| Stage | Method | Path | Purpose / auth & permission | Request | Success response | Specific validation/errors |
|---|---|---|---|---|---|---|
| E | POST | auth/register/ | Create account; A, auth-rate limit | Registration | 201 Registration response | Duplicate case-insensitive username/email; weak password 400 |
| E | POST | auth/login/ | Issue tokens; A | username,password | 200 TokenPair | Inactive/bad credentials 401; normalize username behavior needs audit |
| E | POST | auth/refresh/ | Rotate session; valid refresh | `{refresh}` | 200 TokenPair | Expired, blacklisted, revoked or inactive 401 |
| E | POST | auth/logout/ | Revoke all account sessions; U | `{refresh}` | 204 | Other-account refresh or invalid refresh 400; token_version increment invalidates access tokens too |
| E | POST | auth/password-reset/ | Request challenge; A | `{email}` | 202 Accepted | Invalid email 400; eligibility never disclosed |
| E | POST | auth/password-reset/confirm/ | Consume reset; A | `{token,password}` | 204 | Expired, reused, invalid token or weak password 400 |
| E | POST | auth/verification/ | Request verification; A | `{email}` | 202 Accepted | Same anti-enumeration rules |
| E | POST | auth/verification/confirm/ | Verify email; A | `{token}` | 204 | Wrong purpose/expired/reused 400 |
| E | POST | auth/deactivate/ | Disable own account; U | `{password}` | 204 | Bad password 400; revokes sessions and hides public content |
| E | GET | me/ | Own private profile; U | none | 200 Me | No public access |
| E | PATCH | me/ | Partial profile update; U, self | Me writable subset | 200 Me | Invalid image/length 400; email immutable |
| E | PUT | me/ | Full writable profile update; U, self | Me writable fields | 200 Me | Read-only fields cannot change; audit required-field behavior |
| E | GET | users/ | Profile search; A public active profiles | search,ordering,page | 200 Page<Profile> | Invalid query 400; no email search output |
| E | GET | users/{username}/ | Public profile; A | none | 200 Profile | Private/inactive/missing 404 |
| E | GET | users/{username}/avatar/ | Authorized image; A public or self | none | 200 image bytes | Missing/private image 404; image view policy also audited |
| E | HEAD | users/{username}/avatar/ | Image headers; same as GET | none | 200 headers, no body | Same as GET |

## Tracks, audio and library

| Stage | Method | Path | Purpose / auth & permission | Request | Success response | Specific validation/errors |
|---|---|---|---|---|---|---|
| E | GET | tracks/ | Search/library; A visible only | search,genre,tag,owner UUID,ordering,page | 200 Page<Track> | `owner` filter does not bypass visibility; excessive search 400 |
| E | POST | tracks/ | Create metadata; V becomes owner | TrackWrite | 201 Track | Invalid artists/tags/metadata 400; proposed published+not-ready check is P |
| E | GET | tracks/{track}/ | Metadata; A visible only | none | 200 Track | Private/draft nonowner or deleted 404 |
| E | PATCH | tracks/{track}/ | Edit metadata; O | TrackWrite subset | 200 Track | Taken-down 403; proposed publish-readiness validation 400 |
| E | PUT | tracks/{track}/ | Replace writable metadata; O | TrackWrite | 200 Track | Same as PATCH; title required |
| E | DELETE | tracks/{track}/ | Soft delete and remove audio; O | none | 204 | Storage cleanup asynchronous; association reads must filter deleted tracks |
| E | GET | tracks/{track}/artwork/ | Policy-protected image; A | none | 200 image bytes | Missing/invisible 404 |
| E | HEAD | tracks/{track}/artwork/ | Image headers; A | none | 200 no body | Same as GET |
| E | POST | tracks/{track}/audio/ | Upload source; verified O | multipart file | 202 Audio | Empty/corrupt/unsupported/over-limit/quota/existing asset 400; ingress 413; unverified/takedown 403 |
| E | GET | tracks/{track}/audio/ | Poll processing; O | none | 200 Audio | No asset 404; safe state only, no decoder stderr |
| E | DELETE | tracks/{track}/audio/ | Remove asset/reservation; O | none | 204 | No asset 404; cleanup may lag |
| E | GET | tracks/{track}/stream/ | Play/seek; A visible public or U/T authorized private | Range, If-Range headers; optional ticket query | 200 full or 206 audio/mpeg | 416 invalid range, 503 bytes missing, nonready 404, takedown 403 for visible owner; policy see audio design |
| E | HEAD | tracks/{track}/stream/ | Representation headers; same authorization | optional ticket | 200 headers, no body | Local implementation ignores Range for HEAD |
| E | POST | tracks/{track}/playback-ticket/ | Grant short-lived media credential; U with playback access | none | 200 `{url,expires_in:60}` | Nonready 404, moderated 403; no-store; bearer URL secret |
| E | GET | tracks/{track}/waveform/ | Seek visualization; A visible + ready | none | 200 `{duration,peaks:[0..1]}` | Private/nonready 404; moderated 403 for visible owner |
| E | GET | tracks/{track}/share/ | Metadata link; A visible | none | 200 Share | Never makes private content public |
| E | GET | me/likes/ | Saved tracks; U self | page | 200 Page<Track> | Filter revoked visibility before count |
| E | GET | me/reposts/ | Own repost library; U self | page | 200 Page<Track> | Same visibility rule |

No separate initial personal-library table/API: `tracks/?owner={me.id}`, `playlists/` filtered to the owner in the proposed contract (see note below), and `me/likes/` cover owned/saved music. Current playlist list has no owner filter; add one later or a `me/playlists/` route before promising that filter. Upload replacement currently requires explicit audio deletion first; atomic versioned replacement is future scope.

### Future direct uploads (P, not current multipart API)

| Method | Path | Purpose / auth & permission | Request | Success response | Specific validation/errors |
|---|---|---|---|---|---|
| POST | tracks/{track}/uploads/ | Initiate quarantine; verified O | `{expected_bytes,sha256,content_type}` plus Idempotency-Key header | 201 UploadSession incl scoped upload_url/headers | 400 invalid size/checksum/quota; 409 same key different payload; URL expiry does not finalize audio |
| GET | uploads/{id}/ | Read upload state; session O | none | 200 UploadSession | Other owner 404, expired state retained for polling window |
| POST | uploads/{id}/complete/ | Verify uploaded bytes, enqueue once; session O | `{sha256}`; parts manifest only if multipart provider mode | 202 Audio; idempotent replay returns same accepted asset | 409 incomplete/state conflict; checksum/size mismatch 400; expired 410 |
| DELETE | uploads/{id}/ | Abort/release reservation; session O | none | 204, repeat safe | Already attached asset 409; use audio deletion instead |

## Playlists

| Stage | Method | Path | Purpose / auth & permission | Request | Success response | Specific validation/errors |
|---|---|---|---|---|---|---|
| E | GET | playlists/ | Browse visible playlists; A | search,ordering,page | 200 Page<Playlist> | Track IDs filtered independently; no current owner filter |
| E | POST | playlists/ | Create playlist; U | PlaylistWrite | 201 Playlist | Invalid title/image/visibility 400 |
| E | GET | playlists/{playlist}/ | Read; A public or O/C private | none | 200 Playlist | Hidden/deleted 404 |
| E | PATCH | playlists/{playlist}/ | Edit metadata; O | PlaylistWrite subset | 200 Playlist | Collaborator metadata write 403 |
| E | PUT | playlists/{playlist}/ | Replace metadata; O | PlaylistWrite | 200 Playlist | Same as PATCH; title required |
| E | DELETE | playlists/{playlist}/ | Soft delete; O | none | 204 | No deletion permission for collaborator |
| E | PUT | playlists/{playlist}/items/ | Replace/reorder membership; U+C | ItemsWrite | 200 `{revision:newRevision}` | Stale revision 409; duplicates, >1000 or invisible track 400 |
| E | PUT | playlists/{playlist}/collaborators/ | Add editor; O | `{user:UUID}` | 204 | Self/inactive/missing user 400; repeat safe |
| E | DELETE | playlists/{playlist}/collaborators/ | Remove editor; O | `{user:UUID}` | 204 | Current DELETE body is intentional; future route change requires compatibility review |
| E | GET | playlists/{playlist}/artwork/ | Protected image; A via playlist policy | none | 200 image bytes | Missing/hidden 404 |
| E | HEAD | playlists/{playlist}/artwork/ | Image headers; same policy | none | 200 no body | Same as GET |
| E | GET | playlists/{playlist}/share/ | Link metadata; A visible | none | 200 Share | Does not grant private-track access |

## Search, discovery and social

Search initially uses list `search` parameters, not a fictitious `/search/` route. Track search covers title, description, owner username; user search covers username/name/biography; playlist search covers title/description. Weighted full text and tag taxonomy are later enhancements.

| Stage | Method | Path | Purpose / auth & permission | Request | Success response | Specific validation/errors |
|---|---|---|---|---|---|---|
| E | GET | discovery/ | Ready public tracks; A | mode recent/popular/trending/related, track UUID for related, genre,tag,search,page | 200 Page<Track> | Unknown mode 400, invisible seed 404; malformed seed must become 400 (audit) |
| E | GET | discovery/artists/ | Public active artists with playable public tracks; A | search,ordering,page | 200 Page<Profile> | Inactive/private users excluded |
| E | GET | discovery/playlists/ | Public playlist discovery; A | search,ordering,page | 200 Page<Playlist> | Private tracks still omitted |
| E | PUT | tracks/{track}/like/ | Add like; U visible published track | none | 204 | Nonpublished/unavailable 404; duplicate safe |
| E | DELETE | tracks/{track}/like/ | Remove own like; U | none | 204 | Allowed even after access lost; repeat safe |
| E | PUT | tracks/{track}/repost/ | Add repost; U visible published track | none | 204 | Duplicate safe; private owner-only repost must never leak to followers |
| E | DELETE | tracks/{track}/repost/ | Remove own repost; U | none | 204 | Repeat safe even after access lost |
| E | PUT | users/{username}/follow/ | Follow public active user; U | none | 204 | Self 400, private/inactive target 404; duplicate safe |
| E | DELETE | users/{username}/follow/ | Unfollow; U | none | 204 | Repeat safe |
| E | GET | users/{username}/followers/ | Public relationship list; A public active subject | page | 200 Page<Profile> | Private/inactive subjects 404; hidden follower profiles omitted |
| E | GET | users/{username}/following/ | Public relationship list; A | page | 200 Page<Profile> | Same subject/profile policy |
| E | GET | tracks/{track}/comments/ | Visible comments; A visible track | page,ordering | 200 Page<Comment> | Inactive authors omitted; taken-down track 404 |
| E | POST | tracks/{track}/comments/ | Comment; U visible track | `{body,timestamp?}` | 201 Comment | Empty/oversize body or nonfinite/out-of-duration time 400 |
| E | DELETE | comments/{comment}/ | Delete own comment; U author | none | 204 | Other author 403; hidden track 404; moderator removal workflow P |
| E | GET | feed/ | Own/followed activity; U | page | 200 Page<Activity> | Policy filters actor and track; not a complete notification inbox |
| E | GET | users/{username}/activity/ | Public active actor activity; A | page | 200 Page<Activity> | Private actor 404; hidden tracks filtered |
| P | GET | notifications/ | Recipient inbox; U self | unread=true/false,page | 200 Page<Notification> | No arbitrary recipient filter; recheck resource access |
| P | PATCH | notifications/{id}/ | Mark read; U recipient | `{read:true}` | 200 Notification | Other recipient 404; immutable event fields rejected 400 |
| P | GET | me/notification-preferences/ | Read delivery preferences; U | none | 200 `{in_app,email}` booleans | No marketing opt-in inferred |
| P | PATCH | me/notification-preferences/ | Change preferences; U | optional in_app,email booleans | 200 preferences | Unknown fields/types 400 |
| L | POST | listening-events/ | Minimal authorized analytics; U initial proposal | `{event_id,track,session_id,seconds_listened}` | 202 `{accepted:true}` | Duplicate ID safe, impossible duration/rate 400/429; no royalty claim |

Existing discovery ranks popular by likes + 2×reposts; trending restricts interactions to seven days. Related currently matches genre only. These are deterministic heuristics, not personalized recommendations or verified listening counts.

## Moderation, administration and operations

| Stage | Method | Path | Purpose / auth & permission | Request | Success response | Specific validation/errors |
|---|---|---|---|---|---|---|
| E | POST | reports/ | File complaint; U visible target | Report writable fields | 201 Report | Exactly one target; copyright requires contact_email+rights_statement; invalid/hidden target 400 |
| E | GET | reports/ | Own cases or staff queue; U/R | page | 200 Page<Report> | Nonstaff cannot list another reporter's cases |
| E | GET | reports/{report}/ | Read case; U/R | none | 200 Report | Other reporter 404; sensitive evidence no-store proposed |
| E | POST | reports/{report}/resolve/ | Audited action; S | `{action,note}` action investigate/dismiss/resolve/takedown/suspend | 200 `{status}` | Closed report or invalid target/action 400; cannot suspend self/superuser; note mandatory |
| E | GET | health/ | Database health; A | none | 200 `{service:"NOCTA",status:"ok"}` | Current DB exception not mapped to separate readiness 503 |
| E | GET | schema/ | OpenAPI contract; A | optional schema format negotiation | 200 OpenAPI YAML/JSON | Documentation only, not permission bypass |

Django `/admin/` is outside `/api/v1/`. It is server-side operational administration, not a React frontend or a newly proposed REST CRUD surface. Session login GET/POST requires staff and CSRF; model actions require Django permissions. Restrict ingress and introduce staff MFA before public operation. No generic user suspension REST route is promised beyond audited report resolution. Missing appeal/reinstatement/evidence endpoints require policy approval first.

## Representative wire examples

All identifiers are illustrative, no secrets or credentials are real. Examples show selected responses; Track creation returns its full serializer shape.

```http
POST /api/v1/tracks/
Authorization: Bearer <access>
Content-Type: application/json

{"title":"Night recording","description":"Original recording","genre":"ambient","tags":["field"],"artists":[],"visibility":"private","status":"draft"}
```

```json
{
  "id": "c577770e-02d8-4978-9c84-f52a191c7eba",
  "owner": "3d27edb5-692e-46c7-9a57-d15af1c051b0",
  "title": "Night recording",
  "description": "Original recording",
  "genre": "ambient",
  "tags": ["field"],
  "artists": [],
  "visibility": "private",
  "status": "draft",
  "duration": null,
  "audio_state": null,
  "artwork_url": null,
  "taken_down": false,
  "created_at": "2026-11-09T12:00:00Z",
  "updated_at": "2026-11-09T12:00:00Z"
}
```

Upload: multipart `file=@recording.flac` returns 202:

```json
{"id":"ad84f488-1548-4d96-afd4-bdc1614f3d4e","state":"queued","duration":180.4,"codec":"flac","sample_rate":44100,"original_bytes":18432000}
```

Playlist replacement request `PUT /playlists/{playlist}/items/`:

```json
{"revision":4,"tracks":["c577770e-02d8-4978-9c84-f52a191c7eba"]}
```

Success: `{"revision":5}`; stale repeat returns 409 in the shared error envelope (current code may use generic `error` as conflict code):

```json
{"error":{"code":"error","message":"Request failed","details":{"detail":"Playlist revision changed; reload and retry"}}}
```

Search list response:

```json
{"count":0,"next":null,"previous":null,"results":[]}
```

Private playback ticket response to authenticated issuance:

```json
{"url":"/api/v1/tracks/c577770e-02d8-4978-9c84-f52a191c7eba/stream/?ticket=<redacted>","expires_in":60}
```

Seek request `Range: bytes=0-99` returns `206`, `Content-Type: audio/mpeg`, `Content-Range: bytes 0-99/2886400`, `Content-Length: 100`, `Accept-Ranges: bytes`, `Cache-Control: private, no-store`, and exactly 100 binary bytes. A range beyond size returns 416 and `Content-Range: bytes */2886400`.

Copyright complaint request:

```json
{"track":"c577770e-02d8-4978-9c84-f52a191c7eba","reason":"copyright","details":"I request review of this upload.","contact_email":"claimant@example.com","rights_statement":"I am authorized to submit this claim."}
```

Staff action request: `{"action":"investigate","note":"Evidence received; awaiting review."}`; response `{"status":"investigating"}`. This is workflow data, not a legal finding.

Proposed notification response:

```json
{"id":"5da18cb8-f2e4-4a55-b8b7-9393595bd528","type":"follow","actor":{"username":"artist"},"resource":null,"created_at":"2026-11-09T12:00:00Z","read_at":null}
```

## Contract evolution and acceptance

Additive optional fields can remain v1; incompatible permission, payload, pagination or removal changes need a documented transition or v2. Retain current route aliases only when explicitly needed. Snapshot actual generated OpenAPI in CI and test request/response shapes, read-only fields, all auth states, race conflicts, status codes and error envelopes. Proposed rows must not appear as live routes until implemented and tested. No API implementation is added in Milestone 0.

## Milestone 2 implemented account update

The inventory above remains the M0 baseline (its68 E-method entries are retained for compatibility checks). M1 added operational probes. M2 preserves all existing account routes and public/own-profile shapes, while adding the following **implemented** methods:

| Stage | Method | Path relative to `/api/v1/` | Permission | Request | Success / errors |
|---|---|---|---|---|---|
| M2 | POST | auth/logout-current/ | Active owned JWT session | none |204; subsequent session access/refresh401 |
| M2 | POST | auth/logout-all/ | Active JWT session | none |204; all sessions revoked |
| M2 | POST | auth/verification/resend/ | Public | email |202 generic; malformed400, throttle429 |
| M2 | GET | me/sessions/ | Active JWT session | pagination |200 Page of owned active session dates/id/current, no credentials |
| M2 | DELETE | me/sessions/{id}/ | Active JWT session, owned target | none |204; missing/another owner404 |

Existing logout remains account-wide and requires a valid owned refresh token. Token rotation now has an absolute7-day session lifetime by default, with10-minute access tokens. A database AuthSession row is checked on each access/refresh. Replay is rejected without automatically killing the winning refresh session. Registration/reset optionally accept password_confirm; original response shapes remain. Login now normalizes username lookup case-insensitively. All account/session/me responses are no-store. Email resend invalidates prior same-purpose challenges; SMTP failures retain generic202 and invalidate the unsent challenge.

Pre-M2 JWTs require re-login because they lack session IDs/issuer/audience. This is an intentional auth security rollout change, not an endpoint removal. No catalog/audio/social operation was implemented or redesigned. Exact inventory, payloads, errors, permissions and examples: [account and profile API](ACCOUNT_AND_PROFILE_API.md). Architecture, revocation windows (including separate playback tickets) and limits: [authentication](AUTHENTICATION.md).

## Milestone 3 implemented catalog update

M3 preserves existing routes and strengthens publication/visibility and ordering. Existing68 E-method rows remain a historical inventory; detailed current catalog contracts and examples are in [tracks/library](TRACKS_AND_LIBRARY.md) and [playlists](PLAYLISTS.md). The following implemented additions use the same `/api/v1/` prefix:

| Stage | Method | Relative path | Permission / request | Success / key errors |
|---|---|---|---|---|
| M3 | POST | tracks/{id}/publication/ | Active owner (verified for publication); `{status:"draft" or "published"}` |200 Track; publishing without ready AudioAsset400, foreign visible owner403, hidden404 |
| M3 | GET | me/tracks/ | Active session; own owner predicate fixed server-side |200 Page<Track>; typed state/metadata filters; invalid400 |
| M3 | GET | me/playlists/ | Active session; own playlists only |200 Page<Playlist>; owner/visibility filters cannot widen ownership |
| M3 | GET | users/{username}/tracks/ | Public active profile or self |200 visible owned tracks; private/inactive profile404 for others |
| M3 | GET | playlists/{id}/items/ | Parent viewer policy |200 Page of membership ID/track/title/dense visible position/addition date |
| M3 | POST | playlists/{id}/items/ | Owner/editor; revision,track,optional visible position |200 revision; duplicate/unavailable/limit/position400, stale409 |
| M3 | PATCH | playlists/{id}/items/ | Owner/editor; revision,track,visible position |200 revision; invalid/missing400, stale409 |
| M3 | DELETE | playlists/{id}/items/ | Owner/editor; JSON revision,track |200 revision; absent/inaccessible400, stale409 |

Existing PUT items remains complete-order replacement and returns revision. Its client may remove hidden entries by omitting them; incremental operations preserve hidden relative order. Revision/permissions/visibility are rechecked inside PostgreSQL transactions. Soft track deletion removes memberships, compacts order and increments affected revisions; parent deletion never deletes tracks. Owner/editor/viewer roles are enforced server-side, using the existing normalized collaborator relation.

Publication is now a real readiness gate on existing PATCH/PUT too: absent/queued/processing/failed audio cannot publish, and public reads suppress legacy unready published records. No fake asset or playback URL is created. Track responses add read-only first published_at; Playlist adds updated_at. Non-owner private artist credits are hidden in both output and artist filtering. Genre/tags retain validated normalized simple metadata; complex taxonomy/credit roles remain deferred. Artwork reuses existing bounded private image handling, with no remote URL fetch/new infrastructure. Catalog responses are private,no-store. Authentication/profile/session routes remain unchanged. See the M3 report for the two baseline fixture adjustments required by the strengthened publication contract.

## Milestone 4 implemented media API

[Audio uploads](AUDIO_UPLOADS.md) lists methods, bodies, ownership, responses, errors, retries and throttles for the new session API and retained audio endpoint. [Audio streaming](AUDIO_STREAMING.md) specifies JWT/session-bound tickets, GET/HEAD/ranges, waveform retrieval and caching. New staff-only GET `/api/v1/media/health/` exposes queue counts and heartbeat. Generate the authoritative OpenAPI with `python manage.py spectacular --file openapi.yaml --validate --fail-on-warn`. New upload status includes safe candidate metadata; existing audio DTO duration/sample_rate can be null while asynchronous validation is pending. This replaces synchronous request-time probe behavior without removing M3 routes.

## Milestone 5 implementation update

M5 implemented contracts are authoritative in SEARCH_API.md, DISCOVERY.md and PLAYBACK_EVENTS.md. The existing discovery route now uses genuine publication dates and qualified playback activity rather than social scoring. Legacy search/library APIs remain. New endpoints: GET search/, GET discovery/tracks/, GET discovery/taxonomy/, POST tracks/{id}/playback-sessions/, POST playback-sessions/{id}/complete/. Playlist responses add read-only published_at. Stream accepts optional playback_session; authorization/ranges and media storage stay unchanged.

## Milestone 6 implementation update

M6 retains all existing routes and adds comment GET/PUT/PATCH plus notifications list/unread/read/bulk/dismiss operations. Profiles and tracks gain read-only nested social summaries. Endpoint methods, complete JSON examples, errors, permissions, pagination and limits: FOLLOWING.md, LIKES_AND_REPOSTS.md, COMMENTS.md, ACTIVITY_FEED.md and NOTIFICATIONS.md. Feed opt-in cursors supplement existing pages; legacy user activity remains track-only. No new private-profile access grant or private-follow approval lifecycle exists.


## Milestone 7

Milestone 7 adds reporting withdrawal; copyright intake/status; appeals/status; staff cases/transitions/enforce/restore/link-report; copyright/appeal review; audit reads; staff MFA/roles; review-access and owned account/content notices. See [moderation API](MODERATION_API.md) for request, permission, validation and response contracts.


## Final Milestone 8 integration

The final architecture, production/recovery/security status and external launch gates are
recorded in FINAL_MILESTONE_8_REPORT.md and PRODUCTION_RELEASE_CHECKLIST.md.
The generated FINAL_API_REFERENCE.md/openapi.json and REACT_INTEGRATION_GUIDE.md are the
current contract; earlier milestone reports remain historical evidence. M8 adds restricted
DB roles, encrypted recovery, offline MFA provisioning, private operations checks and
ordered moderation/audit indexes without replacing prior application functionality.
No React/frontend development is included.
