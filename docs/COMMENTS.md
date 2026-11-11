# Track comments

Flat comments reuse the existing model; no replies, parent links or forum hierarchy
are introduced. Hard deletion is appropriate without child replies. Comment-linked
activity and notifications cascade on deletion. Existing records/text/UUIDs are
preserved; migration backfills integer offset_ms from finite nonnegative historical
seconds without changing the original timestamp field. Unrepresentable legacy values
retain a null canonical offset instead of fabricated data.

GET/POST `/api/v1/tracks/{id}/comments/`; GET/PUT/PATCH/DELETE
`/api/v1/comments/{id}/`. POST requires authenticated active actor and public eligible
track. Lists respect existing track visibility plus author privacy; public active
authors are shown, and an authenticated private author can see their own comment.
Only the author may edit/delete. Owned deletion remains possible after source access
changes; edits need an eligible public ready track. Other users' hidden comments404;
non-author edits/deletes of a visible comment403. Anonymous writes/revoked JWT401.

Example POST, optional Idempotency-Key header1–100chars:
```json
{"body":"A beautiful transition","timestamp_ms":1234}
```
Example response201:
```json
{"id":"0e6ff8ef-a8ab-4f16-a373-28b6ee168b68","user":"6e105ff2-afba-4c5b-8188-e2c7ec42745b","author":"listener","body":"A beautiful transition","timestamp":1.234,"timestamp_ms":1234,"created_at":"2026-11-10T08:00:00Z","updated_at":"2026-11-10T08:00:00Z"}
```
Canonical offsets are integer milliseconds; legacy timestamp seconds remains accepted
and returned. Supplying both must agree after nearest-ms rounding. Null means no
offset. Bounds are0..floor(ready duration*1000); unknown/nonfinite/nonpositive duration
cannot bypass validation. Body is required, trimmed, nonempty and<=2000characters;
text is plain untrusted text, not server-rendered HTML. Clients must escape output.
Protected author/track/timestamp fields are read-only where appropriate. Validation400.

With an Idempotency-Key, exact actor/track/body/offset retries return the same comment;
a changed payload409. Without it, separate POSTs intentionally create distinct
comments. Editing later does not resend notification/activity. Lists use existing
Page pagination (20,max100); ordering supports created_at/timestamp/timestamp_ms and
a leading minus, with UUID tie-breaking. Mutation rate limit is the shared
NOCTA_RATE_SOCIAL_COMMENT(default60/hour), also applied to comment reads. No explicit
moderator delete, automated moderation or content-report workflow is added.
