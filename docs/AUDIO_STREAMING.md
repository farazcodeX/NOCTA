# Authorized audio streaming

All API paths use `/api/v1/`. GET/HEAD `tracks/{id}/stream/` evaluates catalog visibility, publication, readiness, moderation and active owner on every request. Anonymous access needs published, public, ready media and the existing profile policy. Owner-authorized private/draft playback uses a valid JWT or playback ticket. Missing eligible resources are hidden; a ready asset whose file is missing returns503. Waveforms follow the same catalog policy via GET `tracks/{id}/waveform/`, returning `{"duration":1.0,"peaks":[0.0,0.5,1.0]}` with actual bounded peaks.

POST `tracks/{id}/playback-ticket/` requires an authorized active JWT session. Leave the body empty to start a track. Response `{"url":"/api/v1/tracks/{id}/stream/?ticket=SIGNED_VALUE","expires_in":60}`. Use that URL directly as a media source; GET/HEAD and Range operate normally. Ticket signing binds track, user, authentication-session UUID, account token version and password fingerprint. Every new request validates expiry, live unrevoked session, account state and current track policy. If Authorization is also supplied it must identify that exact session. Cross-track/user/session substitution fails401. Logout-current, remote session revocation, global logout, password change and deactivation deny the next request as their M2 state changes apply. Older v1 tickets are invalidated by the new signing salt.

To renew, POST to the same endpoint with JSON `{"ticket":"SIGNED_VALUE"}`.
The prior ticket must match the current track, user, live JWT session, account
version and password fingerprint. It may be at most twice the configured
ticket TTL old as renewal proof. Its media permissions still expire after the
original TTL. Invalid or too-old proof returns 400. A browser that slept beyond
this window needs a new start under the original budget.

Tickets are short-lived bearer credentials and may be replayed by a holder during their live session/TTL. Default60seconds, configurable5–120seconds; renew only when needed. They cannot recall bytes already downloaded or stop an already authorized in-flight response. Do not log query strings in ingress/proxies/APM. Use HTTPS for deployment. No persistent playback credentials, public original URLs or DRM claims.

Production `NOCTA_DELIVERY=nginx` sends X-Accel-Redirect only after authorization and single-range validation. Use `deploy/nginx.conf.example` inside your TLS server; private media must be mounted at `/srv/nocta/media/` and must have no public media/static mapping. Internal `/_protected/` and `/_protected_head/` deny direct external requests. Nginx sends file bytes using efficient static delivery; local development streams bounded64KiB chunks through Django. Both responses use audio/mpeg, Accept-Ranges bytes, ETag/Last-Modified and private,no-store. Shared caching is deliberately disabled even for public tracks.

GET without Range returns200/full bytes; closed/open-ended/suffix single ranges return206 with exact Content-Range/Length. Malformed, reversed, unsatisfiable and multiple ranges return416 with `Content-Range: bytes */size`. HEAD returns200/full length with no body and ignores Range. Matching If-Range permits206; stale If-Range returns200. ETag is representation-specific (Nginx's static-file validator after handoff; active-version UUID in local delivery). Do not assume validators are identical across delivery modes. Streaming/waveforms use `NOCTA_RATE_MEDIA` (2000/hour), new ticket issuance uses `NOCTA_RATE_PLAYBACK_TICKET` (30/hour by default).
Renewals have a separate account budget sized to one player at the configured
refresh cadence plus two requests per hour for timing variation. Both budgets
remain bounded and shared across the account’s tabs and sessions.

`scripts/verify_media_http.py` provides reproducible actual Nginx + Gunicorn + separate worker verification, including exact byte slices, HEAD,416,If-Range, no-store, internal path denial, ticket revocation/expiry and explicit publication. It creates/drops a disposable PostgreSQL database and uses synthetic audio; requires CREATE DATABASE permission, Docker and usable decoder namespaces. This checks real HTTP behavior locally, not TLS, CDN or production load capacity.
