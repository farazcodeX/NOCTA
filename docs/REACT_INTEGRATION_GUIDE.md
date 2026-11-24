# React integration guide — NOCTA backend contract

No React application or UI is included. Use FINAL_API_REFERENCE.md and the strict
machine-readable openapi.json for every operation/field/parameter. Generate a typed
client from that artifact, not from historical milestone proposals. This guide
explains the implemented product flow; domain documents provide policy detail.

## Origins, authentication and errors

Use the configured HTTPS API origin and `/api/v1/` prefix. JSON requests use
Content-Type: application/json. Authenticated requests use `Authorization: Bearer
<access JWT>`. The backend returns JSON access/refresh tokens, not HttpOnly JWT
cookies. API credentialed CORS is disabled; exact allowed HTTPS origins are required.
Django Admin is separate session+CSRF+OTP authentication and is not a React login API.

Recommended initial browser policy: keep access and refresh tokens in memory and
require login again after reload/tab loss. Serialize refresh requests: each refresh
is single-use and rotates; concurrent tabs/requests must not race the same token.
Replace both returned tokens atomically and retry a failed request once after a
successful refresh. Session lifetime is absolute, not extended by rotation. Revoked,
suspended or expired sessions require appropriate login/review access, not an infinite
refresh loop. Persistent cross-reload login needs an explicitly designed BFF/secure
HttpOnly-cookie/CSRF architecture; it is not implemented by these endpoints. Do not
prescribe localStorage as a universal token store. Memory also remains vulnerable
to active XSS: escape content, minimize third-party scripts, adopt a suitable CSP,
and never log/store tokens in analytics, exception breadcrumbs or URLs except the
short-lived media ticket returned for the native browser player.

Ordinary API JSON bearer requests do not use Django session cookies and do not require
an admin CSRF token. Secure cookie/CSRF rules still apply to Admin. HTTPS is mandatory.
M8 explicitly allows the Idempotency-Key request header and exposes Content-Range,
Accept-Ranges, ETag, X-Request-ID and Retry-After to allowed browser origins.

Errors use HTTP status plus the envelope, for example:

```json
{"error":{"code":"invalid","message":"Request failed","details":{"title":["This field may not be blank."]}}}
```

Do not branch on human message wording. 400: fix input;401: expired/revoked/missing
credentials;403: permission/current enforcement;404: unavailable or hidden resource;
409: reload revision/state and resolve conflict;429: respect Retry-After and back off;
500/503: service/dependency failure, bounded retry and display a safe error. Capture
X-Request-ID for support without credentials or private request bodies.

Page responses are `{count,next,previous,results}`; default20/max100 and `page`/
`page_size`. URLs may be absolute; follow only the trusted API origin. Filtering and
ordering are allowlisted per operation in OpenAPI. Feed optionally supports signed
keyset `pagination=cursor`; its count/previous are null, next is the continuation.
Never parse/rewrite a cursor or assume a frozen history after privacy changes.

## Registration, email verification and profile

POST auth/register/ (anonymous):

```json
{"username":"artist","email":"artist@example.test","password":"<strong password>","password_confirm":"<same password>"}
```

201 (passwords never returned):

```json
{"id":"11111111-1111-4111-8111-111111111111","username":"artist","email":"artist@example.test"}
```

POST auth/verification/ or verification/resend/ with `{"email":"artist@example.test"}`
returns202 `{"detail":"If eligible, an email has been sent."}` whether or not an
eligible account exists. The approved mail channel delivers a one-time token, not
an API response. POST auth/verification/confirm/ with `{"token":"<email token>"}`
returns204. Tokens are single-use/expiring; never read console mail in a deployed UI.

POST auth/login/ with `{"username":"artist","password":"<password>"}` returns200:

```json
{"access":"<access JWT>","refresh":"<refresh JWT>"}
```

POST auth/refresh/ with `{"refresh":"<current refresh JWT>"}` returns the same two
keys with a rotated refresh. GET me/sessions/ lists owned sessions; DELETE
me/sessions/{id}/ revokes that session. POST auth/logout-current/ with empty body
returns204; logout-all/ revokes all. Legacy auth/logout/ accepts refresh and revokes
account-wide; prefer explicit current/all routes. Clear in-memory credentials after
logout even if a response is lost. Native media requests recheck session validity.

Password reset: POST auth/password-reset/ with email returns generic202; confirm
with token/password and optional matching password_confirm returns204 and revokes
sessions. Profile email is not publicly editable. Account deactivation requires
password and revokes access; it is not an immediate data-erasure API.

GET/PATCH me/ reads/edits biography, first_name, last_name, privacy and optional
multipart avatar. Email/verified/quota/used bytes are read-only. Example edit:

```json
{"first_name":"Artist","biography":"Independent music","private":false}
```

Public GET users/ and users/{username}/ expose only public active/unrestricted
profiles, never email/quota. Artist identity is the existing User and track credits;
there is no separate artist signup, follow identity or copyright-ownership claim.

## Tracks, upload, processing and publication

POST tracks/ authenticated as a verified creator:

```json
{"title":"Quartz","description":"An original recording","genre":"ambient","tags":["quartz"],"artists":["11111111-1111-4111-8111-111111111111"],"visibility":"private"}
```

The result201 is a Track DTO with UUID, owner, title/description/genre/tags/artists,
visibility/status/taken_down, timestamps, nullable duration/audio_state/artwork_url
and read-only social summary. Owner is server-derived; credits grant no edit rights.
Default is private draft. GET me/tracks/ is the owner's library; public users/{name}/
tracks/ is separately privacy-filtered. PATCH tracks/{id}/ edits owned metadata.
Deletion may be denied by an evidence hold. Never submit taken_down/counters/owner.

Initiate POST tracks/{id}/uploads/ with a stable Idempotency-Key (1–100 characters):

```json
{"expected_bytes":88244,"sha256":"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa","replace":false}
```

The checksum is optional; if supplied use the actual file SHA256. Example201:

```json
{"id":"22222222-2222-4222-8222-222222222222","track":"33333333-3333-4333-8333-333333333333","state":"initialized","expected_bytes":88244,"sha256":"","expires_at":"2026-11-11T12:00:00Z","error":"","version":null}
```

PUT uploads/{upload-id}/content/ with multipart field `file` and the original File.
Let the browser generate multipart Content-Type/boundary. Then POST
uploads/{upload-id}/complete/ with empty body:202 means queued, not playable.
GET uploads/{upload-id}/ polls owned state with bounded backoff and rate limits.
States include initialized/receiving/uploaded/queued/processing/ready/failed/rejected/
cancelled/expired. Ready exposes a typed media-version DTO; failures expose safe codes,
not decoder output or storage keys. Supported source formats: MP3/WAV/FLAC/AAC/M4A/
Ogg/Opus under configured size/duration/quota/codec restrictions. This is whole-file
upload, not chunk-resumable upload or an object-storage URL. The legacy audio POST
remains compatible, but explicit upload sessions are preferred.

Use replace=true for a new version of an existing track. A failed replacement keeps
the previous ready audio/publication playable unless policy restricts it; do not clear
working player metadata just because a replacement failed. Retry/cancel routes and
ownership/state constraints are in OpenAPI/AUDIO_UPLOADS.md. Never synthesize a ready
state from upload progress; wait for the worker result.

After media-ready, POST tracks/{id}/publication/ with `{"status":"published"}` and,
if intended, PATCH visibility public. Ready draft is still private to its owner;
public search requires published/public/currently eligible media and owner. Unpublish
with draft. Publishing is explicit and can be denied by account/content restrictions.

## Playlists and collaboration

POST playlists/ with `{"title":"Night music","description":"A selection","visibility":"private"}`.
The Playlist DTO includes revision, owner, collaborator IDs and visible track UUIDs.
Use paginated GET playlists/{id}/items/ for membership/order rather than assuming the
unpaginated UUID array is suitable for a large list. Position is dense among currently
visible items; hidden member tracks never grant playback access.

POST items/ `{"track":"<track UUID>","revision":0}` appends; PATCH items/
`{"track":"<track UUID>","position":0,"revision":1}` moves; PUT items/
`{"tracks":["<UUID B>","<UUID A>"],"revision":2}` replaces/reorders the visible request.
Mutations return200 `{"revision":3}`. On409 reload before presenting/retrying an edit;
do not silently overwrite another editor. DELETE items/ also takes track/revision.

Owner PUT/DELETE playlists/{id}/collaborators/ with `{"user":"<user UUID>"}` returns204.
Collaborators can edit membership/order; only owner edits metadata/privacy/collaborators.
Collaboration never grants access to private member tracks. Public eligible playlists
appear in discovery; private/restricted playlists remain unavailable to outsiders.

## Search, discovery and playback metrics

GET search/?q=quartz&type=track (also supported profile/artist/playlist kinds) returns
ranked typed results with bounded paging. Use only documented q/genre/tag/creator/
duration/date/ordering parameters. Query text limits, taxonomy and sort rules are in
SEARCH_API.md. GET discovery/tracks/?mode=recent|popular|trending or related with a
track UUID returns only currently eligible sources. Public profiles/credits are
attribution, not a license or permission grant. GET discovery/taxonomy/?kind=genre|tag
provides normalized available labels; no unrelated external search service exists.

Popularity/trending count qualified playback credits, not likes/reposts or ticket
requests. POST tracks/{id}/playback-sessions/ creates a public-track attempt201:

```json
{"id":"44444444-4444-4444-8444-444444444444","track":"33333333-3333-4333-8333-333333333333","expires_at":"2026-11-11T13:00:00Z","completed":false}
```

Append playback_session=<attempt UUID> to the actual authorized stream. After actual
progress, POST playback-sessions/{id}/complete/ with `{"seconds":30.0}` returns200
`{"credited":true}` or false for an already counted attempt/day. The server checks
elapsed time, progress bounds, live session/version/public policy, expiry and account
budgets. Required progress is min(30s,max(0.1s,half duration)); don't send a completion
immediately or treat a seek position as verified listening. These are abuse-bounded
engagement metrics, not exact human listening/royalty evidence. Private/anonymous
playback does not produce public credits.

## Exact browser audio contract

1. Read authorized Track metadata. For a signed-in private/public audition POST
   tracks/{id}/playback-ticket/ with Authorization and empty body.200:

```json
{"url":"/api/v1/tracks/33333333-3333-4333-8333-333333333333/stream/?ticket=<short-lived signed ticket>","expires_in":60}
```

2. Resolve the returned relative URL against the trusted API origin; don't prepend
   /api/v1/ again or construct a storage path. A native audio element can use this
   returned URL without an Authorization header. Keep the URL only in memory;
   exclude it from logs, monitoring, links and referrers. The default60s expiry is
   configurable5–120s; always use expires_in. Public anonymous playback may use the
   ordinary stream URL but does not count authenticated engagement.
3. Native seeking issues Range automatically. Full GET200 and valid Range206 return
   audio/mpeg, Accept-Ranges: bytes, Content-Length, ETag, Last-Modified and private,
   no-store.206 includes Content-Range. Single closed/open/suffix ranges are supported;
   invalid/unsatisfiable/multiple ranges416. HEAD returns metadata without body and
   ignores Range. If-Range with a matching entity validator retains Range; stale
   validator yields full200. No browser filesystem/CDN/original-file URL is exposed.
4. Each new stream/seek revalidates live user/session/content policy. Expired ticket401,
   restricted/hidden source404 or policy403 must stop or renew authorization appropriately.
   The same ticket endpoint accepts JSON renewal proof from the preceding ticket and
   requires the same live JWT session. Keep one warm ticket in memory and replace
   the audio source only when it needs a valid ticket for new media requests.
   A media element may give an opaque error. Preserve playback position only
   after authorization and avoid unbounded retries. See [streaming](AUDIO_STREAMING.md)
   for the separate renewal budget and proof expiry. Honor user pause and autoplay rules.
5. Optional playback_session can be added to that ticket URL using normal URL query
   handling. It must match the same user/AuthSession/track/version. A ticket binds a
   real session; using it with a different Authorization session fails. HEAD, ticket
   creation and failed ranges never count a stream handoff.
6. GET tracks/{id}/waveform/ with appropriate JWT returns duration and normalized peaks:

```json
{"duration":1.0,"peaks":[0.0,0.12,0.08,0.0]}
```

   Peaks are normalized amplitudes in chronological bins, not raw PCM or private keys;
   map bin index proportionally over duration. Actual bin count is bounded/configured,
   not a fixed frontend sample rate. Moderation/privacy also applies here.

Already delivered bytes or an in-flight authorized response cannot be recalled.
M8 actual Nginx/local TLS tests cover Range, ticket expiry/session revocation,
quarantine/suspension denial and restoration. No DRM/copy-prevention promise.

## Social, feed and notifications

PUT/DELETE users/{username}/follow/, tracks/{id}/like/ and repost/ use empty bodies
and return204 idempotently. Private/inactive/suspended targets are unavailable;
follows do not grant private content. Public social counts exclude hidden actors;
Track.social contains likes_count/reposts_count/comments_count/liked/reposted.
Own flags are null for anonymous clients. GET me/likes/, me/reposts/, followers/,
following/ and public user activity routes use current policy and pagination.

POST tracks/{id}/comments/, optional Idempotency-Key:

```json
{"body":"Beautiful transition","timestamp_ms":1234}
```

201 returns id/user/author/body/timestamp (seconds)/timestamp_ms/created_at/updated_at.
Offsets must lie in ready known duration. Legacy seconds input remains; if both are
supplied they must agree. Treat body/profile/track text as untrusted plain text and
escape rendering. Author alone edits/deletes comments; moderation holds/restrictions
can prevent mutation. No replies/thread hierarchy is implemented.

GET feed/ is authenticated followed+self eligible activity; users/{username}/activity/
is public track-only compatibility browsing. Feed has page or opt-in cursor mode.
Public playlist events never include hidden member contents. Privacy/enforcement is
rechecked at read time; do not treat cached activity as a playback grant.

GET notifications/ and unread-count/ poll only owned visible notifications. POST
notifications/{id}/ marks read; DELETE dismisses; POST notifications/read/ with
`{"ids":["<UUID>"]}` (max100) atomically marks a validated owned set. Counts/source
visibility may change after undo/privacy/moderation. These are in-app rows, not push/
SMS/email notification integrations. Don't invent subscription endpoints.

## Reporting, restrictions, appeals and staff

POST reports/ with exactly one supported target and category:

```json
{"track":"33333333-3333-4333-8333-333333333333","reason":"spam","details":"Describe the issue"}
```

Own GET reports/ or reports/{id}/ returns limited status/details; POST withdraw/ is
allowed only while report/case is open. Duplicates return the same report or409 for
a changed issue payload. Reporter identity/internal notes are never shown to the
reported user. Formal copyright intake is separate; see COPYRIGHT_WORKFLOW.md for
policy-configurable required identity/work/contact/signature/declarations.
A complaint is not automatic proof or an automatic takedown.

GET me/restrictions/ and me/content-restrictions/ return owned action identifiers,
kind and timing (content notices include target UUIDs). POST appeals/:

```json
{"content_action":"55555555-5555-4555-8555-555555555555","reason":"Please independently review this decision"}
```

201:

```json
{"id":"66666666-6666-4666-8666-666666666666","account_action":null,"content_action":"55555555-5555-4555-8555-555555555555","state":"pending","created_at":"2026-11-11T12:00:00Z"}
```

One eligible appeal per action; it does not pause enforcement. Suspended active users
POST review-access/ with their existing username/password for a limited access token
usable only for owned notices/appeals. It cannot refresh, play audio, mutate catalog
or access ordinary me/. Deactivated accounts need operator assistance. Restoration
requires fresh normal login; old sessions never resurrect.

Staff APIs are separate least-privilege role/MFA workflows, not ordinary user controls.
No API returns TOTP seeds. Enrollment is an offline approved ceremony; staff/mfa/
only verifies an existing device/code plus password for the live JWT session.
See STAFF_ONBOARDING.md and MODERATION_API.md. No moderation dashboard is included.

## Client reliability and compatibility

Use stable idempotency keys for upload/comment network retries; don't generate a new
key on each retry. Keep playlist/case revisions and handle409 visibly. Poll uploads/
notifications with bounded backoff within configured per-operation budgets. Recheck
metadata/authorization after privacy, deactivation, suspension or moderation changes.
Respect expires_at/UTC ISO8601 timestamps and server-returned duration/byte headers.

M8 retains126 implemented operations and established route names/fields. Deliberate
security change: password-only API OTP enrollment now refuses and requires protected
offline provisioning. HSTS is opt-in until real TLS/domain confirmation. Error
responses/headers and the canonical schema are now explicitly documented. No cookie
JWT flow, private-follow approvals, object-storage adapter, AI moderation, external
push, resumable upload, HLS, payments or frontend is represented as implemented.

Ingress/network failures are a separate layer from Django's JSON envelope: an
oversized request can receive413 at Nginx, and a disconnected upstream can produce
502/504. Check HTTP status and Content-Type before parsing JSON, retain a generic
safe error if no envelope exists, and apply bounded service retries. Never show a
proxy response body as trusted HTML. These responses do not grant access or expose
private media; application-produced errors retain the generated JSON contract.
