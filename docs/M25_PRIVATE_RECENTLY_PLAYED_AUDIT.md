# M25 Private Recently Played

## Baseline and scope

M25 started at `69d732c027c2ef11069112a26e1e5d2349f6e865` on `feat/frontend-m24-premium-visual-evolution`. The only workspace exception was the explicitly approved untracked preparation audit. Implementation is on `feat/backend-m25-private-recently-played`. The preparation audit remained untracked and byte-identical. No AGENTS.md was found in the repository or at the workspace root.

Library now has a Recently Played section with a timestamp, artwork, existing Track Detail links and play and queue controls. History can be removed per track or cleared with a confirmation dialog. It uses the existing collection loader, empty and retry states, track rows, responsive wrapping and shared dialog. The M24 shell, navigation, glass and player presentation required no changes.

## Qualification and recording

1. On an authenticated initial play of a public, published track, the existing ticket request opts in to a history attempt. The server checks public catalog eligibility, current authenticated session, current audio version and valid duration. The ticket carries the signed attempt identity and the response supplies the threshold. Existing ticket authorization still governs media delivery. Guests and private tracks skip this attempt.
2. The server marks the first authorized media GET after file and range checks. A ticket request, metadata-only HEAD, invalid range or failed media lookup cannot mark the attempt delivered. Renewed tickets carry the original signed attempt identity when the renewal proof is accepted.
3. The player requires actual forward media-clock progression while unpaused, unmuted and at nonzero volume. It accumulates the lesser of plausible media progress and elapsed wall time. Seek, pause, waiting, playing transitions and media source changes discard the prior sample. Duplicate timestamps and jumps do not count. The threshold is five seconds or half the track duration, whichever is shorter.
4. The player submits once per logical attempt. The server checks the same account and authentication session, a live, delivered attempt, current catalog eligibility, the recorded media version, server-observed elapsed time and finite bounded progress. A retry of a completed attempt returns 204 without changing the history timestamp. A new qualifying replay moves the existing row to the top.
5. The recording request runs asynchronously and does not gate playback. Logout and player teardown abort pending client submissions. History-only database errors while creating an attempt or marking delivery fall back to normal playback, and a separate completion failure leaves playback running.

Progress is browser-observed and server-bounded. It demonstrates media advancement, with no ability to verify acoustic output, hearing, or a human's presence. A modified authenticated client could wait after a real authorized handoff and report plausible progress. An outage, discarded sample, aggressively throttled browser or session expiry can omit an entry. Failed submissions have no persistent local retry queue.

## Storage, API and privacy

Migration `discovery/0004_recently_played.py` creates RecentlyPlayed with a unique listener/track pair and an index on listener, descending last-played time and track ID. It adds a discriminator to the existing expiring PlaybackSession model. Existing attempts default to the metrics purpose. Metrics completion and delivery exclude the history purpose and the history completion path does not read or update aggregate credits, charts or recommendations.

| Method and path | Purpose |
|---|---|
| GET `/api/v1/me/recently-played/` | Current listener's eligible history, newest first, with track UUID as tie-breaker. Standard pagination and batched track, artwork, credit and social metadata. |
| DELETE `/api/v1/me/recently-played/{id}/` | Idempotently remove the current listener's row by track UUID and invalidate that listener's attempts for the track. |
| DELETE `/api/v1/me/recently-played/` | Clear the current listener's rows and attempts. |
| POST `/api/v1/playback-sessions/{id}/recently-played/` | Complete one authenticated, delivered history attempt. |
| POST `/api/v1/tracks/{id}/playback-ticket/` | Optional `recently_played` initial-ticket field and optional attempt metadata. Existing callers keep their prior request and success response. |

Reads and mutations are authenticated and marked private/no-store. Deletes reveal no cross-account existence. Read-time visibility excludes private, unpublished, deleted, taken-down, unready and moderated tracks under the existing public catalog policy. History grants no media permission. Both account and track deletion cascade. Under account locks, history keeps the latest 200 distinct tracks, pruning the oldest on successful recording. It has no age cutoff or dedicated worker. Two-hour attempts use the existing discovery cleanup. Remove and clear share the same account lock as completion and invalidate pending attempts even if their network response arrives later.

Frontend queries are keyed by authentication scope. Account transitions clear cached queries. On a successful mutation, the Library cancels old requests, removes affected cached rows, and revalidates. The recording path invalidates only the same account's Recently Played query. There is no client storage of history. Requests and changes use the established JavaScript client and generated API operations.

## Design references

Reviewed the approved M24 desktop and mobile treatment, NOCTA's tracked design guide, the accessible Apple Design Skill repository, and the existing cached Skill and mirrored HIG layout guidance. The following attempted URLs each failed with curl error 56, `CONNECT tunnel failed, response 403`.

- https://developer.apple.com/design/human-interface-guidelines/
- https://liquidglassdesign.com/
- https://motionsites.ai/
- https://motionsites.ai/?prompt=record-shelf

The existing section, controls and dialog served as the implementation reference. [Apple Design Skill](https://github.com/dickwu/apple-design-skill) · [NOCTA design guide](APPLE_DESIGN_LANGUAGE.md) · [M24 audit](M24_PREMIUM_VISUAL_EVOLUTION_AUDIT.md)

## Bundle measurements

Both parent and feature were built with `npm run build -- --manifest`. Totals follow the static import graph from index.html, count each emitted JS asset once and use per-asset Node zlib for compressed sizes. Library remains deferred.

| Initial JavaScript bytes | M24 | M25 |
|---|---:|---:|
| Minified | 491679 | 494050 |
| Gzip | 147415 | 148084 |
| Brotli | 128259 | 128924 |

Initial minified growth is 2,371 bytes (0.48%). No dependency was added.

## Verification

- PostgreSQL 17, disposable local database. `.venv/bin/pytest --ds=nocta.settings.test -q tests/test_discovery.py tests/test_playback_renewal.py tests/test_tracks_playlists.py` passed **119 tests**. The five history cases covered authorized GET handoff, rejected early progress, HEAD and invalid ranges, same-account/different-session denial, cross-account denial, renewal retaining one attempt, retries, replay ordering, tie-breaking, pagination, unique integrity, retention and remove/clear races with pending attempts. Privacy and readiness changes and attempt expiry were exercised. Existing M15 renewal and M17 collaboration assertions passed.
- `npm test -- src/features/{playback,library,discovery,social,track} src/routes src/components` passed **88 tests in nine files**. Coverage included history loading, independent retry, playback sampling, seek and mute suppression, duplicate samples and continuity through source changes.
- Production preview, Debian Chromium and real Django playback fixture. `npx --no-install playwright test -c .m25-preview.config.mjs` selected `tests/real-playback/history.spec.js` and passed **two journeys**. One verified qualified playback, replay reordering, queueing without interruption, track navigation, removal, confirmation and clear, and an account switch with data still present in the first account. The other verified anonymous playback, a failed media start, and an injected history-write failure during continuing audio.
- Development frontend with the real Django fixture and one Chromium worker. `npx --no-install playwright test -c .m25-local.config.mjs` passed the **six** targeted legacy Discovery, collaboration, Library continuity, Search continuity, and M24 listening/shell cases in that run. The M22 profile case required the social fixture, which includes Guest session. It passed with `-g 'M22 artist overview and co-credits at 1440px'` against that fixture. An initial M25 run against the development frontend timed out while the frontend was being updated. The fixed production build reproduced the recording flow. An early preview run also exposed a test race clicking through before Library had mounted. Subsequent tests wait for the Library heading.
- The production history journey passed axe WCAG A/AA checks in Library with reduced motion and checked horizontal overflow at 1920 × 1080, 1600 × 900, 1440 × 900, 1280 × 800, 768 × 1024, 390 × 844 and 375 × 812. Escape returned focus to the clear trigger. Browser evidence is limited to Chromium with fixture tracks.
- Ruff, ESLint, Prettier, strict OpenAPI validation, generated API reference comparison, the 139-operation client contract and production build passed.

[Desktop history](../frontend/docs/screenshots/m25/1440-history.png) · [Mobile history](../frontend/docs/screenshots/m25/375-history.png) · [Mobile confirmation](../frontend/docs/screenshots/m25/375-confirm.png) · [Mobile empty state](../frontend/docs/screenshots/m25/375-empty.png)
