# Final API reference

**140 documented API operations.**
Generated from `docs/openapi.json`; regenerate with `python scripts/export_openapi.py && python scripts/export_api_reference.py`. The schema contains complete field types, bounds, file-upload media types, parameters, response schemas and error envelopes. See REACT_INTEGRATION_GUIDE.md for complete request flows and browser/player security. Existing domain documents remain detailed policy references.

All API paths are versioned under `/api/v1/`. JWT authentication and optional anonymous access follow the security column; staff routes additionally require role permission and MFA as described in MODERATION_API.md. Django Admin is an OTP/CSRF-protected administrative surface, not a React API. No private media filesystem paths are public API inputs.

| Method | Path | Security | Request schema | Response codes |
|---|---|---|---|---|
| GET | `/api/v1/appeals/` | reviewJwtAuth | none | 200, 400, 401, 403, 404, 429, 500 |
| POST | `/api/v1/appeals/` | reviewJwtAuth | application/json: AppealInputRequest; application/x-www-form-urlencoded: AppealInputRequest; multipart/form-data: AppealInputRequest | 201, 400, 401, 403, 409, 413, 415, 429, 500 |
| GET | `/api/v1/appeals/{id}/` | reviewJwtAuth | none | 200, 400, 401, 403, 404, 429, 500 |
| POST | `/api/v1/auth/deactivate/` | jwtAuth | application/json: DeactivationRequest; application/x-www-form-urlencoded: DeactivationRequest; multipart/form-data: DeactivationRequest | 204, 400, 401, 403, 409, 413, 415, 429, 500, 503 |
| POST | `/api/v1/auth/login/` | anonymous | application/json: LoginRequest; application/x-www-form-urlencoded: LoginRequest; multipart/form-data: LoginRequest | 200, 400, 401, 409, 413, 415, 429, 500, 503 |
| POST | `/api/v1/auth/logout-all/` | jwtAuth | none | 204, 400, 401, 403, 409, 429, 500, 503 |
| POST | `/api/v1/auth/logout-current/` | jwtAuth | none | 204, 400, 401, 403, 409, 429, 500, 503 |
| POST | `/api/v1/auth/logout/` | jwtAuth | application/json: LogoutRequest; application/x-www-form-urlencoded: LogoutRequest; multipart/form-data: LogoutRequest | 204, 400, 401, 403, 409, 413, 415, 429, 500, 503 |
| POST | `/api/v1/auth/password-reset/` | jwtAuth / anonymous | application/json: ChallengeRequestRequest; application/x-www-form-urlencoded: ChallengeRequestRequest; multipart/form-data: ChallengeRequestRequest | 202, 400, 401, 403, 409, 413, 415, 429, 500, 503 |
| POST | `/api/v1/auth/password-reset/confirm/` | jwtAuth / anonymous | application/json: ChallengeConfirmRequest; application/x-www-form-urlencoded: ChallengeConfirmRequest; multipart/form-data: ChallengeConfirmRequest | 204, 400, 401, 403, 409, 413, 415, 429, 500, 503 |
| POST | `/api/v1/auth/refresh/` | anonymous | application/json: RefreshRequest; application/x-www-form-urlencoded: RefreshRequest; multipart/form-data: RefreshRequest | 200, 400, 401, 409, 413, 415, 429, 500, 503 |
| POST | `/api/v1/auth/register/` | jwtAuth / anonymous | application/json: RegistrationRequest; application/x-www-form-urlencoded: RegistrationRequest; multipart/form-data: RegistrationRequest | 201, 400, 401, 403, 409, 413, 415, 429, 500, 503 |
| POST | `/api/v1/auth/verification/` | jwtAuth / anonymous | application/json: ChallengeRequestRequest; application/x-www-form-urlencoded: ChallengeRequestRequest; multipart/form-data: ChallengeRequestRequest | 202, 400, 401, 403, 409, 413, 415, 429, 500, 503 |
| POST | `/api/v1/auth/verification/confirm/` | jwtAuth / anonymous | application/json: ChallengeConfirmRequest; application/x-www-form-urlencoded: ChallengeConfirmRequest; multipart/form-data: ChallengeConfirmRequest | 204, 400, 401, 403, 409, 413, 415, 429, 500, 503 |
| POST | `/api/v1/auth/verification/resend/` | jwtAuth / anonymous | application/json: ChallengeRequestRequest; application/x-www-form-urlencoded: ChallengeRequestRequest; multipart/form-data: ChallengeRequestRequest | 202, 400, 401, 403, 409, 413, 415, 429, 500, 503 |
| DELETE | `/api/v1/comments/{id}/` | jwtAuth | none | 204, 400, 401, 403, 404, 409, 429, 500 |
| GET | `/api/v1/comments/{id}/` | jwtAuth | none | 200, 400, 401, 403, 404, 429, 500 |
| PATCH | `/api/v1/comments/{id}/` | jwtAuth | application/json: PatchedCommentRequest; application/x-www-form-urlencoded: PatchedCommentRequest; multipart/form-data: PatchedCommentRequest | 200, 400, 401, 403, 404, 409, 413, 415, 429, 500 |
| PUT | `/api/v1/comments/{id}/` | jwtAuth | application/json: CommentRequest; application/x-www-form-urlencoded: CommentRequest; multipart/form-data: CommentRequest | 200, 400, 401, 403, 404, 409, 413, 415, 429, 500 |
| GET | `/api/v1/copyright-complaints/` | jwtAuth | none | 200, 400, 401, 403, 404, 429, 500 |
| POST | `/api/v1/copyright-complaints/` | jwtAuth | application/json: CopyrightInputRequest; application/x-www-form-urlencoded: CopyrightInputRequest; multipart/form-data: CopyrightInputRequest | 201, 400, 401, 403, 409, 413, 415, 429, 500 |
| GET | `/api/v1/copyright-complaints/{id}/` | jwtAuth | none | 200, 400, 401, 403, 404, 429, 500 |
| GET | `/api/v1/discovery/` | jwtAuth / anonymous | none | 200, 400, 401, 403, 404, 429, 500 |
| GET | `/api/v1/discovery/artists/` | jwtAuth / anonymous | none | 200, 400, 401, 403, 404, 429, 500 |
| GET | `/api/v1/discovery/playlists/` | jwtAuth / anonymous | none | 200, 400, 401, 403, 404, 429, 500 |
| GET | `/api/v1/discovery/recommendations/` | jwtAuth | none | 200, 400, 401, 403, 404, 429, 500 |
| GET | `/api/v1/discovery/taxonomy/` | jwtAuth / anonymous | none | 200, 400, 401, 403, 429, 500 |
| GET | `/api/v1/discovery/tracks/` | jwtAuth / anonymous | none | 200, 400, 401, 403, 404, 429, 500 |
| GET | `/api/v1/feed/` | jwtAuth | none | 200, 400, 401, 403, 404, 429, 500 |
| GET | `/api/v1/health/` | anonymous | none | 200, 400, 429, 500, 503 |
| GET | `/api/v1/health/live/` | anonymous | none | 200, 400, 429, 500 |
| GET | `/api/v1/health/ready/` | anonymous | none | 200, 400, 429, 500, 503 |
| GET | `/api/v1/me/` | jwtAuth | none | 200, 400, 401, 403, 429, 500 |
| PATCH | `/api/v1/me/` | jwtAuth | application/json: PatchedMeRequest; application/x-www-form-urlencoded: PatchedMeRequest; multipart/form-data: PatchedMeRequest | 200, 400, 401, 403, 409, 413, 415, 429, 500, 503 |
| PUT | `/api/v1/me/` | jwtAuth | application/json: MeRequest; application/x-www-form-urlencoded: MeRequest; multipart/form-data: MeRequest | 200, 400, 401, 403, 409, 413, 415, 429, 500, 503 |
| GET | `/api/v1/me/content-restrictions/` | reviewJwtAuth | none | 200, 400, 401, 403, 404, 429, 500 |
| GET | `/api/v1/me/likes/` | jwtAuth | none | 200, 400, 401, 403, 404, 429, 500 |
| GET | `/api/v1/me/notification-preferences/` | jwtAuth | none | 200, 400, 401, 403, 429, 500 |
| PATCH | `/api/v1/me/notification-preferences/` | jwtAuth | application/json: PatchedNotificationPreferenceRequest; application/x-www-form-urlencoded: PatchedNotificationPreferenceRequest; multipart/form-data: PatchedNotificationPreferenceRequest | 200, 400, 401, 403, 409, 413, 415, 429, 500 |
| GET | `/api/v1/me/playlists/` | jwtAuth | none | 200, 400, 401, 403, 404, 429, 500 |
| GET | `/api/v1/me/playlists/shared/` | jwtAuth | none | 200, 400, 401, 403, 404, 429, 500 |
| DELETE | `/api/v1/me/recently-played/` | jwtAuth | none | 204, 400, 401, 403, 409, 429, 500 |
| GET | `/api/v1/me/recently-played/` | jwtAuth | none | 200, 400, 401, 403, 404, 429, 500 |
| DELETE | `/api/v1/me/recently-played/{id}/` | jwtAuth | none | 204, 400, 401, 403, 404, 409, 429, 500 |
| GET | `/api/v1/me/reposts/` | jwtAuth | none | 200, 400, 401, 403, 404, 429, 500 |
| GET | `/api/v1/me/restrictions/` | reviewJwtAuth | none | 200, 400, 401, 403, 404, 429, 500 |
| GET | `/api/v1/me/sessions/` | jwtAuth | none | 200, 400, 401, 403, 404, 429, 500 |
| DELETE | `/api/v1/me/sessions/{id}/` | jwtAuth | none | 204, 400, 401, 403, 404, 409, 429, 500 |
| GET | `/api/v1/me/tracks/` | jwtAuth | none | 200, 400, 401, 403, 404, 429, 500 |
| GET | `/api/v1/me/upload-settings/` | jwtAuth | none | 200, 400, 401, 403, 429, 500 |
| GET | `/api/v1/me/uploads/` | jwtAuth | none | 200, 400, 401, 403, 404, 429, 500 |
| GET | `/api/v1/media/health/` | jwtAuth | none | 200, 400, 401, 403, 429, 500 |
| GET | `/api/v1/notifications/` | jwtAuth | none | 200, 400, 401, 403, 404, 429, 500 |
| POST | `/api/v1/notifications/read-all/` | jwtAuth | application/json: ReadAllRequest; application/x-www-form-urlencoded: ReadAllRequest; multipart/form-data: ReadAllRequest | 200, 400, 401, 403, 409, 413, 415, 429, 500 |
| POST | `/api/v1/notifications/read/` | jwtAuth | application/json: BulkRequest; application/x-www-form-urlencoded: BulkRequest; multipart/form-data: BulkRequest | 200, 400, 401, 403, 404, 409, 413, 415, 429, 500 |
| GET | `/api/v1/notifications/unread-count/` | jwtAuth | none | 200, 400, 401, 403, 429, 500 |
| DELETE | `/api/v1/notifications/{id}/` | jwtAuth | none | 204, 400, 401, 403, 404, 409, 429, 500 |
| GET | `/api/v1/notifications/{id}/` | jwtAuth | none | 200, 400, 401, 403, 404, 429, 500 |
| POST | `/api/v1/notifications/{id}/` | jwtAuth | none | 200, 400, 401, 403, 404, 409, 429, 500 |
| POST | `/api/v1/playback-sessions/{id}/complete/` | jwtAuth | application/json: CompletionRequest; application/x-www-form-urlencoded: CompletionRequest; multipart/form-data: CompletionRequest | 200, 400, 401, 403, 404, 409, 413, 415, 429, 500 |
| POST | `/api/v1/playback-sessions/{id}/recently-played/` | jwtAuth | application/json: HistoryProgressRequest; application/x-www-form-urlencoded: HistoryProgressRequest; multipart/form-data: HistoryProgressRequest | 204, 400, 401, 403, 404, 409, 413, 415, 429, 500 |
| GET | `/api/v1/playlists/` | jwtAuth / anonymous | none | 200, 400, 401, 403, 404, 429, 500 |
| POST | `/api/v1/playlists/` | jwtAuth | application/json: PlaylistRequest; application/x-www-form-urlencoded: PlaylistRequest; multipart/form-data: PlaylistRequest | 201, 400, 401, 403, 409, 413, 415, 429, 500 |
| DELETE | `/api/v1/playlists/{id}/` | jwtAuth | none | 204, 400, 401, 403, 404, 409, 429, 500 |
| GET | `/api/v1/playlists/{id}/` | jwtAuth / anonymous | none | 200, 400, 401, 403, 404, 429, 500 |
| PATCH | `/api/v1/playlists/{id}/` | jwtAuth | application/json: PatchedPlaylistRequest; application/x-www-form-urlencoded: PatchedPlaylistRequest; multipart/form-data: PatchedPlaylistRequest | 200, 400, 401, 403, 404, 409, 413, 415, 429, 500 |
| PUT | `/api/v1/playlists/{id}/` | jwtAuth | application/json: PlaylistRequest; application/x-www-form-urlencoded: PlaylistRequest; multipart/form-data: PlaylistRequest | 200, 400, 401, 403, 404, 409, 413, 415, 429, 500 |
| GET | `/api/v1/playlists/{id}/artwork/` | jwtAuth / anonymous | none | 200, 400, 401, 403, 404, 429, 500 |
| DELETE | `/api/v1/playlists/{id}/collaborators/` | jwtAuth | application/json: CollaboratorRequest; application/x-www-form-urlencoded: CollaboratorRequest; multipart/form-data: CollaboratorRequest | 204, 400, 401, 403, 404, 409, 413, 415, 429, 500 |
| GET | `/api/v1/playlists/{id}/collaborators/` | jwtAuth | none | 200, 400, 401, 403, 404, 429, 500 |
| PUT | `/api/v1/playlists/{id}/collaborators/` | jwtAuth | application/json: CollaboratorRequest; application/x-www-form-urlencoded: CollaboratorRequest; multipart/form-data: CollaboratorRequest | 204, 400, 401, 403, 404, 409, 413, 415, 429, 500 |
| DELETE | `/api/v1/playlists/{id}/items/` | jwtAuth | application/json: ItemEditRequest; application/x-www-form-urlencoded: ItemEditRequest; multipart/form-data: ItemEditRequest | 200, 400, 401, 403, 404, 409, 413, 415, 429, 500 |
| GET | `/api/v1/playlists/{id}/items/` | jwtAuth / anonymous | none | 200, 400, 401, 403, 404, 429, 500 |
| PATCH | `/api/v1/playlists/{id}/items/` | jwtAuth | application/json: PatchedItemEditRequest; application/x-www-form-urlencoded: PatchedItemEditRequest; multipart/form-data: PatchedItemEditRequest | 200, 400, 401, 403, 404, 409, 413, 415, 429, 500 |
| POST | `/api/v1/playlists/{id}/items/` | jwtAuth | application/json: ItemEditRequest; application/x-www-form-urlencoded: ItemEditRequest; multipart/form-data: ItemEditRequest | 200, 400, 401, 403, 404, 409, 413, 415, 429, 500 |
| PUT | `/api/v1/playlists/{id}/items/` | jwtAuth | application/json: ItemMutationRequest; application/x-www-form-urlencoded: ItemMutationRequest; multipart/form-data: ItemMutationRequest | 200, 400, 401, 403, 404, 409, 413, 415, 429, 500 |
| GET | `/api/v1/playlists/{id}/share/` | jwtAuth / anonymous | none | 200, 400, 401, 403, 404, 429, 500 |
| GET | `/api/v1/reports/` | jwtAuth | none | 200, 400, 401, 403, 404, 429, 500 |
| POST | `/api/v1/reports/` | jwtAuth | application/json: ReportRequest; application/x-www-form-urlencoded: ReportRequest; multipart/form-data: ReportRequest | 201, 400, 401, 403, 409, 413, 415, 429, 500 |
| GET | `/api/v1/reports/{id}/` | jwtAuth | none | 200, 400, 401, 403, 404, 429, 500 |
| POST | `/api/v1/reports/{id}/resolve/` | jwtAuth | application/json: ResolutionRequest; application/x-www-form-urlencoded: ResolutionRequest; multipart/form-data: ResolutionRequest | 200, 400, 401, 403, 404, 409, 413, 415, 429, 500 |
| POST | `/api/v1/reports/{id}/withdraw/` | jwtAuth | none | 200, 400, 401, 403, 404, 409, 429, 500 |
| POST | `/api/v1/review-access/` | anonymous | application/json: ReviewAccessInputRequest; application/x-www-form-urlencoded: ReviewAccessInputRequest; multipart/form-data: ReviewAccessInputRequest | 200, 400, 403, 409, 413, 415, 429, 500, 503 |
| GET | `/api/v1/search/` | jwtAuth / anonymous | none | 200, 400, 401, 403, 404, 429, 500 |
| GET | `/api/v1/staff/appeals/` | jwtAuth; staff policy | none | 200, 400, 401, 403, 404, 429, 500 |
| GET | `/api/v1/staff/appeals/{id}/` | jwtAuth; staff policy | none | 200, 400, 401, 403, 404, 429, 500 |
| POST | `/api/v1/staff/appeals/{id}/decide/` | jwtAuth; staff policy | application/json: AppealChangeRequest; application/x-www-form-urlencoded: AppealChangeRequest; multipart/form-data: AppealChangeRequest | 200, 400, 401, 403, 404, 409, 413, 415, 429, 500 |
| GET | `/api/v1/staff/audit/` | jwtAuth; staff policy | none | 200, 400, 401, 403, 404, 429, 500 |
| GET | `/api/v1/staff/audit/{id}/` | jwtAuth; staff policy | none | 200, 400, 401, 403, 404, 429, 500 |
| GET | `/api/v1/staff/cases/` | jwtAuth; staff policy | none | 200, 400, 401, 403, 404, 429, 500 |
| GET | `/api/v1/staff/cases/{id}/` | jwtAuth; staff policy | none | 200, 400, 401, 403, 404, 429, 500 |
| POST | `/api/v1/staff/cases/{id}/enforce/` | jwtAuth; staff policy | application/json: EnforcementInputRequest; application/x-www-form-urlencoded: EnforcementInputRequest; multipart/form-data: EnforcementInputRequest | 201, 400, 401, 403, 404, 409, 413, 415, 429, 500 |
| GET | `/api/v1/staff/cases/{id}/history/` | jwtAuth; staff policy | none | 200, 400, 401, 403, 404, 429, 500 |
| POST | `/api/v1/staff/cases/{id}/link-report/` | jwtAuth; staff policy | application/json: LinkReportInputRequest; application/x-www-form-urlencoded: LinkReportInputRequest; multipart/form-data: LinkReportInputRequest | 200, 400, 401, 403, 404, 409, 413, 415, 429, 500 |
| POST | `/api/v1/staff/cases/{id}/restore/` | jwtAuth; staff policy | application/json: RestoreInputRequest; application/x-www-form-urlencoded: RestoreInputRequest; multipart/form-data: RestoreInputRequest | 200, 400, 401, 403, 404, 409, 413, 415, 429, 500 |
| POST | `/api/v1/staff/cases/{id}/transition/` | jwtAuth; staff policy | application/json: CaseChangeRequest; application/x-www-form-urlencoded: CaseChangeRequest; multipart/form-data: CaseChangeRequest | 200, 400, 401, 403, 404, 409, 413, 415, 429, 500 |
| GET | `/api/v1/staff/copyright/` | jwtAuth; staff policy | none | 200, 400, 401, 403, 404, 429, 500 |
| GET | `/api/v1/staff/copyright/{id}/` | jwtAuth; staff policy | none | 200, 400, 401, 403, 404, 429, 500 |
| POST | `/api/v1/staff/copyright/{id}/decide/` | jwtAuth; staff policy | application/json: CopyrightChangeRequest; application/x-www-form-urlencoded: CopyrightChangeRequest; multipart/form-data: CopyrightChangeRequest | 200, 400, 401, 403, 404, 409, 413, 415, 429, 500 |
| POST | `/api/v1/staff/mfa/` | jwtAuth; staff policy | application/json: MFAInputRequest; application/x-www-form-urlencoded: MFAInputRequest; multipart/form-data: MFAInputRequest | 200, 400, 401, 403, 409, 413, 415, 429, 500, 503 |
| POST | `/api/v1/staff/roles/` | jwtAuth; staff policy | application/json: StaffRoleInputRequest; application/x-www-form-urlencoded: StaffRoleInputRequest; multipart/form-data: StaffRoleInputRequest | 200, 400, 401, 403, 409, 413, 415, 429, 500 |
| GET | `/api/v1/tracks/` | jwtAuth / anonymous | none | 200, 400, 401, 403, 404, 429, 500 |
| POST | `/api/v1/tracks/` | jwtAuth | application/json: TrackRequest; application/x-www-form-urlencoded: TrackRequest; multipart/form-data: TrackRequest | 201, 400, 401, 403, 409, 413, 415, 429, 500 |
| DELETE | `/api/v1/tracks/{id}/` | jwtAuth | none | 204, 400, 401, 403, 404, 409, 429, 500 |
| GET | `/api/v1/tracks/{id}/` | jwtAuth / anonymous | none | 200, 400, 401, 403, 404, 429, 500 |
| PATCH | `/api/v1/tracks/{id}/` | jwtAuth | application/json: PatchedTrackRequest; application/x-www-form-urlencoded: PatchedTrackRequest; multipart/form-data: PatchedTrackRequest | 200, 400, 401, 403, 404, 409, 413, 415, 429, 500 |
| PUT | `/api/v1/tracks/{id}/` | jwtAuth | application/json: TrackRequest; application/x-www-form-urlencoded: TrackRequest; multipart/form-data: TrackRequest | 200, 400, 401, 403, 404, 409, 413, 415, 429, 500 |
| GET | `/api/v1/tracks/{id}/artwork/` | jwtAuth / anonymous | none | 200, 400, 401, 403, 404, 429, 500 |
| DELETE | `/api/v1/tracks/{id}/audio/` | jwtAuth | none | 204, 400, 401, 403, 404, 409, 429, 500 |
| GET | `/api/v1/tracks/{id}/audio/` | jwtAuth | none | 200, 400, 401, 403, 404, 429, 500 |
| POST | `/api/v1/tracks/{id}/audio/` | jwtAuth | multipart/form-data: UploadRequest | 202, 400, 401, 403, 404, 409, 413, 415, 429, 500 |
| GET | `/api/v1/tracks/{id}/comments/` | jwtAuth / anonymous | none | 200, 400, 401, 403, 404, 429, 500 |
| POST | `/api/v1/tracks/{id}/comments/` | jwtAuth | application/json: CommentRequest; application/x-www-form-urlencoded: CommentRequest; multipart/form-data: CommentRequest | 201, 400, 401, 403, 404, 409, 413, 415, 429, 500 |
| DELETE | `/api/v1/tracks/{id}/like/` | jwtAuth | none | 204, 400, 401, 403, 404, 409, 429, 500 |
| PUT | `/api/v1/tracks/{id}/like/` | jwtAuth | none | 204, 400, 401, 403, 404, 409, 429, 500 |
| POST | `/api/v1/tracks/{id}/playback-sessions/` | jwtAuth | none | 201, 400, 401, 403, 404, 409, 429, 500 |
| POST | `/api/v1/tracks/{id}/playback-ticket/` | jwtAuth | application/json: PlaybackTicketRequestRequest; application/x-www-form-urlencoded: PlaybackTicketRequestRequest; multipart/form-data: PlaybackTicketRequestRequest | 200, 400, 401, 403, 404, 409, 413, 415, 429, 500 |
| POST | `/api/v1/tracks/{id}/publication/` | jwtAuth | application/json: PublicationRequest; application/x-www-form-urlencoded: PublicationRequest; multipart/form-data: PublicationRequest | 200, 400, 401, 403, 404, 409, 413, 415, 429, 500 |
| DELETE | `/api/v1/tracks/{id}/repost/` | jwtAuth | none | 204, 400, 401, 403, 404, 409, 429, 500 |
| PUT | `/api/v1/tracks/{id}/repost/` | jwtAuth | none | 204, 400, 401, 403, 404, 409, 429, 500 |
| GET | `/api/v1/tracks/{id}/share/` | jwtAuth / anonymous | none | 200, 400, 401, 403, 404, 429, 500 |
| GET | `/api/v1/tracks/{id}/stream/` | playbackTicket / jwtAuth / anonymous | none | 200, 206, 400, 401, 403, 404, 416, 429, 500, 503 |
| HEAD | `/api/v1/tracks/{id}/stream/` | playbackTicket / jwtAuth / anonymous | none | 200, 400, 401, 403, 404, 429, 500, 503 |
| POST | `/api/v1/tracks/{id}/uploads/` | jwtAuth | application/json: InitiateRequest; application/x-www-form-urlencoded: InitiateRequest; multipart/form-data: InitiateRequest | 201, 400, 401, 403, 404, 409, 413, 415, 429, 500 |
| GET | `/api/v1/tracks/{id}/waveform/` | jwtAuth / anonymous | none | 200, 400, 401, 403, 404, 429, 500 |
| DELETE | `/api/v1/uploads/{id}/` | jwtAuth | none | 204, 400, 401, 403, 404, 409, 429, 500 |
| GET | `/api/v1/uploads/{id}/` | jwtAuth | none | 200, 400, 401, 403, 404, 429, 500 |
| POST | `/api/v1/uploads/{id}/complete/` | jwtAuth | none | 202, 400, 401, 403, 404, 409, 429, 500 |
| PUT | `/api/v1/uploads/{id}/content/` | jwtAuth | multipart/form-data: UploadRequest | 200, 400, 401, 403, 404, 409, 413, 415, 429, 500 |
| POST | `/api/v1/uploads/{id}/retry/` | jwtAuth | none | 202, 400, 401, 403, 404, 409, 429, 500 |
| GET | `/api/v1/users/` | jwtAuth / anonymous | none | 200, 400, 401, 403, 404, 429, 500 |
| GET | `/api/v1/users/{username}/` | jwtAuth / anonymous | none | 200, 400, 401, 403, 404, 429, 500 |
| GET | `/api/v1/users/{username}/activity/` | jwtAuth / anonymous | none | 200, 400, 401, 403, 404, 429, 500 |
| GET | `/api/v1/users/{username}/artist-highlights/` | jwtAuth / anonymous | none | 200, 400, 401, 403, 404, 429, 500 |
| GET | `/api/v1/users/{username}/avatar/` | jwtAuth / anonymous | none | 200, 400, 401, 403, 404, 429, 500 |
| DELETE | `/api/v1/users/{username}/follow/` | jwtAuth | none | 204, 400, 401, 403, 404, 409, 429, 500 |
| PUT | `/api/v1/users/{username}/follow/` | jwtAuth | none | 204, 400, 401, 403, 404, 409, 429, 500 |
| GET | `/api/v1/users/{username}/followers/` | jwtAuth / anonymous | none | 200, 400, 401, 403, 404, 429, 500 |
| GET | `/api/v1/users/{username}/following/` | jwtAuth / anonymous | none | 200, 400, 401, 403, 404, 429, 500 |
| GET | `/api/v1/users/{username}/tracks/` | jwtAuth / anonymous | none | 200, 400, 401, 403, 404, 429, 500 |
