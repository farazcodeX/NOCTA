# Audio uploads

All paths below are relative to `/api/v1/`. Uploads require an active, verified JWT-authenticated track owner; collaborators/credited artists gain no upload authority. Moderated or deleted tracks are ineligible. Hidden resources return 404; visible non-owned resources return 403. Responses omit storage keys and use private/no-store.

| Method and path | Request | Success | Retry / errors |
|---|---|---|---|
| POST `tracks/{id}/uploads/` | JSON below; optional `Idempotency-Key` (1–100 chars) | 201 session | Same key and same track/size/checksum returns same session; conflicting payload or pending track 409 |
| PUT `uploads/{id}/content/` | multipart `file` | 200 session uploaded | Only initialized sessions; interrupted/invalid transfers cancel and release quota; initiate a new session |
| POST `uploads/{id}/complete/` | empty body | 202 session queued | Idempotent after completion, 409 incomplete/expired |
| GET `uploads/{id}/` | none | 200 session + version metadata | Poll with backoff; only owner |
| DELETE `uploads/{id}/` | none | 204 | Cancels incomplete/candidate work, fences worker and releases ledger; active ready media 409 |
| POST `uploads/{id}/retry/` | empty body | 202 queued | Only transient failed jobs, max 3 explicit retries; 409 invalid state |
| POST `tracks/{id}/audio/` | multipart `file` | 202 compatible AudioAsset DTO | Retained one-request initiation/content/completion wrapper; expensive validation remains asynchronous |
| GET/DELETE `tracks/{id}/audio/` | none | 200 DTO / 204 | Existing owner API; DELETE removes all media versions/accounting |

Initiation example:
```json
{"expected_bytes":88278,"sha256":"cf19cdd25108ba53fd323290633bb1433a5add850a5064e7fc774d0a5ad040e5","replace":false}
```
Response shape (UUIDs abbreviated here):
```json
{"id":"upload-uuid","track":"track-uuid","state":"initialized","expected_bytes":88278,"sha256":"","expires_at":"2026-11-09T22:00:00Z","error":"","version":null}
```
Use returned real UUIDs. On completion `version` contains safe metadata: id/state/original_bytes/sha256/duration/codec/container/sample_rate/channels/bitrate/bit_depth/playback_bytes/profile/playback_metadata. Unknown fields remain null/blank until processing. States: initialized → receiving → uploaded → queued → processing → ready; failures become queued (automatic retry), failed (eligible explicit retry), rejected (invalid media), cancelled or expired. A 202 response does not imply playability.

Content is a bounded whole-file multipart transfer, not resumable chunks. At 100 MiB default this keeps state and integrity manageable; interrupted content must restart in a new session. File payloads spool after 1 MiB and storage copies bounded chunks. Client names/extensions/MIME and completion claims never establish validity. Actual bytes must equal declared size and stay below server limit. Server computes SHA-256; optional supplied SHA must match. Initial signatures identify MP3, WAV, FLAC, AAC, MP4/M4A or Ogg candidates; the worker subsequently checks actual container/codec and decodability.

Quota is administratively managed per User (`quota_bytes`, default 1 GiB). Initiation reserves declared bytes + 1 MiB under the account row lock; actual upload count enforces that declaration. Worker expands the reservation for estimated output before processing and commits original + actual MP3 bytes + serialized waveform bytes. Until ready, used_bytes includes reservations; retained superseded versions remain charged. Cancellation/rejection releases quota; terminal transient failures retain/charge the original for retry. One pending upload per track is constrained in PostgreSQL, plus configurable per-account pending-session/job limits. Reconciliation reports mismatches and can repair safely.

Replacement uses `replace:true` at initiation. Playback and published readiness continue using the old ready version while the candidate processes, including failure. Final activation switches the pointer atomically. Explicit deletion uses the audio endpoint, not cancellation of a ready session.

Validation/quota errors are 400, authentication 401, permission 403/404, lifecycle conflicts 409, rate limits 429; storage outages may yield 5xx and can leave safely retained state for retry/expiry. Retrying completion after a lost response is safe. Initiation/content/status/cancel share `NOCTA_RATE_UPLOAD` (30/hour); completion and retry use independent 30/hour budgets. Database-backed DRF throttles are approximate under concurrency; row locks and constraints enforce hard storage/workload limits. Poll conservatively or tune the shared upload budget for your client.

## Rights declarations

M13.5 adds `rights_declaration` to upload initiation and the compatibility
multipart upload. Read the current policy from `me/upload-settings/`.
Undeclared audio can be processed as a draft, but publication requires
attestation for the active rendition. An undeclared replacement cannot
activate on a published track. See [rights provenance](M13_5_RIGHTS_PROVENANCE.md).
