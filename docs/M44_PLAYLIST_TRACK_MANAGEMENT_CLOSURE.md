# M44 — Playlist Track Management

**M44 CLOSED — VERIFIED IN CURRENT COMBINED INTEGRATION.**

The implementation and tests were committed locally as `496674144ca43eb3c35dbedf04c7658a9f52ff49` on `feat/frontend-m41-artist-profile-editor`, with parent `cb5b0240f1c5394997b65d1467ec9d42fd295b7f`. M24 remains an ancestor, and the M41, M42, M42.1, and M43 implementation commits remain intact. [M41–M43 execution record](M41_M43_COMMIT_PLAN.md#execution-record) · [Verified Git status](../../../nocta-m44-1-review.cINaPK/status-after.txt)

## Scope and implementation

M44 lets playlist owners and authorized shared editors move or remove individual entries from Playlist Detail. It preserves the M43 Add tracks picker and the existing player and queue. Playlist Detail reuses the existing revision-checked item mutations and query refresh logic. Backend source, API contracts, and collaboration roles are unchanged. [Playlist Detail](../frontend/src/features/library/PlaylistDetail.jsx) · [Playlist data and mutation helpers](../frontend/src/features/library/data.js) · [Library styles](../frontend/src/styles/library.css) · [Playlist API contract](PLAYLISTS.md)

| Role | Reorder | Remove | Add |
| --- | --- | --- | --- |
| Playlist owner | Allowed | Allowed | Allowed |
| Authorized shared editor | Allowed | Allowed | Allowed |
| Read-only viewer | Not allowed | Not allowed | Not allowed |

The UI gates editing on the existing server-provided capability. The server remains authoritative for permission and revision checks. The combined browser check switched from owner to read-only viewer in the same document and verified that all three editing controls disappeared.

## M44.1 shared-editor polling consistency

**Displayed rows, authoritative ordering, move positions, and mutation revision must describe the same coherent playlist snapshot before a move can execute.**

The original integration review reproduced a split between two reads. The editor still saw `Midnight Run → Bare horizons → Broken cover study` after the owner moved Broken cover study to the top. The editor's background poll returned the new authoritative order and revision while the paginated rows stayed stale. M44 calculated a move from the newer order and submitted the newer revision. The server returned HTTP 200 because the revision was current, so the stale-revision conflict handler had nothing to reject. The accepted move contradicted the displayed order. The M43 baseline already had the split between the two reads. Its older visible-index calculation produced an accepted no-op in the same reproduction. [Pre-fix reproduction](../../../nocta-m44-review.TnC5sY/browser-race.log) · [Committed baseline comparison](../../../nocta-m44-review.TnC5sY/browser-baseline.log)

M44.1 compares loaded row IDs, positions, and page counts to the authoritative order from the detail poll. A mismatch keeps the last rows visible, disables Move controls, and announces the track refresh. If synchronization fails, the controls stay disabled and the track list offers a retry. The move handler checks the visible order and both cached responses again before submitting. Lower-revision detail responses cannot replace a newer accepted detail response, and the row refresh cancels superseded row requests. A genuine mutation conflict still refreshes the playlist and requires a deliberate retry. [Playlist Detail tests](../frontend/src/features/library/PlaylistDetail.test.jsx)

### Decisive fresh two-account regression

The owner and an authorized editor used separate Chromium contexts. The owner moved Broken cover study to the top. The editor's poll received revision `4` while the test held back the row refresh and the old rows remained visible. Both Move controls stayed disabled, and an attempted click issued zero writes. After the rows synchronized, a deliberately replayed revision `3` detail response left the accepted order and revision intact.

The editor then deliberately moved Midnight Run down. The test recorded exactly one PATCH with revision `4` and zero-based position `2`. Chromium and the server agreed on **Broken cover study → Bare horizons → Midnight Run**. There was no automatic move or retry during synchronization. The values describe this fixture. [Fresh Chromium log](../../../nocta-m44-1-review.cINaPK/browser.log) · [Refresh-state screenshot](../../../nocta-m44-1-review.cINaPK/m44-screenshots/playlist-refreshing-dark.png) · [Browser regression source](../frontend/tests/real-social/playlist-track-management.spec.js)

## Acceptance criteria and fresh evidence

| Area | Verified behavior |
| --- | --- |
| Reordering | Move Up and Move Down calculate the adjacent target position from rows that agree with the authoritative order and revision. First and last boundaries are disabled. The order persists after reload, duplicate pending writes are blocked, and failed writes preserve the visible order. A conflict refreshes the list and requires another user action. |
| Removal | The confirmation states that the catalog track stays available. Cancel and Escape preserve order and restore focus to the trigger. Successful removal updates Playlist Detail and moves focus to the Tracks heading. First, middle, and last entry removals preserve the order of the remaining entries. Removal leaves the catalog track and its media intact. |
| M43 picker compatibility | Add → move → remove → re-add passed in one authenticated session with successive revisions. The picker retained its search term, the existing journey still paginated search results, and the removed track remained available to add again. Owner, editor, and viewer permissions remained intact. |
| Playback and queue | During moves, polling, additions, and removals, the tests checked advancing playback, current track identity, the active audio source, and the queue. Removing currently playing, queued, and nonqueued tracks from the playlist did not pause, seek, or reload the audio in the tested scenarios. Playlist membership and the live queue retain their existing separate behavior. |
| Accessibility and layout | Chromium covered 1440 px desktop, 768 px tablet, and 375 px mobile in Light and Dark with reduced motion. The scanned states had no horizontal overflow and zero axe violations. Checks covered keyboard moves, disabled control semantics, the refresh status region, dismissal, and focus restoration. The failed-refresh component test verified recovery through the existing keyboard-accessible retry button. |

[Middle-entry and picker lifecycle evidence](../../../nocta-m44-1-review.cINaPK/browser.log) · [Dark mobile confirmation](../../../nocta-m44-1-review.cINaPK/screenshots/confirm-375-dark.png) · [Light tablet confirmation](../../../nocta-m44-1-review.cINaPK/screenshots/confirm-768-light.png) · [M43 closure](M43_PLAYLIST_TRACK_PICKER_CLOSURE.md) · [NOCTA design guide](APPLE_DESIGN_LANGUAGE.md)

## Verification record

Logs and screenshots linked outside the repository are workspace-local evidence. They require the original workspace artifacts to resolve from another checkout. The finalization rerun passed 45 focused frontend tests, four real-backend Chromium journeys on PostgreSQL 17.12, frontend validation, the 139-operation contract check, focused formatting and syntax checks, and the production frontend build. [Finalization logs](../../../nocta-release-m44.4pW1wq/NOCTA_RELEASE_READINESS.md#evidence-and-completion-status)

### Original M44 implementation verification

The original focused run passed 43 frontend tests, including 11 Playlist Detail tests, and two real-backend Chromium journeys. Those checks covered reordering, removal, and the M43 picker before the shared-editor polling defect was found in the subsequent integration review. [Original frontend log](../../../nocta-m44.MsXCwm/unit.log) · [Original Chromium log](../../../nocta-m44.MsXCwm/final/browser.log) · [Desktop ordering](../../../nocta-m44.MsXCwm/final/screenshots/playlist-order-desktop-light.png) · [Dark mobile ordering](../../../nocta-m44.MsXCwm/final/screenshots/playlist-order-mobile-dark.png) · [Mobile confirmation](../../../nocta-m44.MsXCwm/final/screenshots/playlist-remove-mobile-light.png)

### M44.1 focused bug-fix verification

The earlier fix run passed 45 frontend tests and four real-backend Chromium journeys. The targeted regression failed against the pre-fix implementation and passed with the correction. These are historical supporting results. [Fix frontend log](../../../nocta-m44-1.u7qT5r/unit-final.log) · [Fix Chromium log](../../../nocta-m44-1.u7qT5r/browser.log) · [Pre-fix regression log](../../../nocta-m44-1.u7qT5r/pre-fix-regression.log) · [Fix refresh screenshot](../../../nocta-m44-1.u7qT5r/m44-screenshots/playlist-refreshing-dark.png)

### Fresh combined M43/M44 integration verification

The fresh run is the closure evidence for the combined checkout. The four browser journeys covered the combined picker lifecycle and account switch, M44 management, the two-account polling regression, and the M43 picker regression.

| Check | Fresh result |
| --- | --- |
| Focused frontend suite | 45 passed across four files, including 13 Playlist Detail tests. [Frontend log](../../../nocta-m44-1-review.cINaPK/unit.log) |
| Real-backend Chromium | Four journeys passed on disposable PostgreSQL 17.12. [Chromium log](../../../nocta-m44-1-review.cINaPK/browser.log) |
| `npm run validate` | Passed. [Validation log](../../../nocta-m44-1-review.cINaPK/validate.log) |
| `npm run contract:check` | Passed with 139 operations. [Contract log](../../../nocta-m44-1-review.cINaPK/contract.log) |
| `npm run build` | Passed. [Build log](../../../nocta-m44-1-review.cINaPK/build.log) |
| Prettier, browser-spec syntax, and `git diff --check` | Passed. [Prettier and syntax command output](../../../nocta-m44-1-review.cINaPK/format.log) |

## Known limitations

- Verification used Chromium. Other browsers, physical devices, and spoken screen-reader output were not verified.
- No standalone PostgreSQL backend suite was rerun in the fresh integration review because backend source and API contracts were unchanged. The Chromium journeys exercised the real disposable backend.
- Existing offset-pagination concurrency limitations remain outside M44. Concurrent membership changes can still shift offset pages.
