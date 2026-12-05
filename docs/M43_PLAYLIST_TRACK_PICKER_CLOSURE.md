# M43 — Playlist Collaboration and Track Picker Integration

**M43 CLOSED — VERIFIED**

Implementation was committed locally as `05e5f9c85bec5e0d445fb9fce6b9f02802787ee6` after independent validation of its staged candidate. The combined integration evidence in this report comes from the earlier working tree on `feat/frontend-m41-artist-profile-editor` at baseline `7901bb998267d2a002f53366d9a92f36721b991a`. [Independent validation record](M41_M43_COMMIT_PLAN.md#execution-record)

## Scope and implementation

Playlist Detail offers an in-context Add tracks dialog to owners and authorized editors. It searches the playable catalog in bounded pages, identifies tracks already added, and appends one track per action with the current playlist revision. It uses the existing discovery queries and playlist-item API. A stale revision refreshes the playlist before an explicit retry. The picker preserves Playlist Detail, playback, queue, and the existing global Search add flow. [Approved implementation brief](../../../attachments/61d45823-0bb9-425f-b48d-414954f91bb1/Pasted%20text.txt)

Implementation is in [Playlist Detail](../frontend/src/features/library/PlaylistDetail.jsx), [PlaylistTrackPicker](../frontend/src/features/library/PlaylistTrackPicker.jsx), and [library styles](../frontend/src/styles/library.css). It reuses [playlist mutation helpers](../frontend/src/features/library/data.js) and existing discovery and dialog infrastructure.

## Original acceptance criteria and evidence

| Criterion | Current evidence |
| --- | --- |
| Allow owners and authorized editors to add. Exclude read-only viewers and preserve server authority and collaboration behavior. | The real browser journey performs owner and editor adds, revokes editor access, and checks that the read-only viewer has no add control. Existing PostgreSQL collaboration and revision contracts passed. |
| Show matching playable tracks, pagination, loading, empty and exhausted states. Identify existing members and reject stale search responses. | The picker tests cover loading, empty, pagination, and a delayed obsolete result. Chromium verifies a bounded catalog, Load more, the Already added state, and that private tracks are excluded from search. Catalog transport retry and announcement are inherited from the shared collection state. A picker-specific transport-failure browser check was outside the rerun. |
| Refresh contents on success without navigating. Handle duplicates and unavailable tracks distinctly. Refresh after a conflict, wait for a deliberate retry, and use the fresh revision. | Picker tests cover the two validation messages and revision changes. Chromium verifies in-place success, a real HTTP 409 with one attempt, and a later deliberate append at the refreshed revision. |
| Preserve playback position, queue, playlist order, and the global Search add flow. | The browser journey checks playback time, queue entries, final item order, the current Playlist Detail URL, and the original track-to-playlist flow from Search. |
| Provide a named dialog, visible focus, keyboard navigation, Escape and focus restoration. Maintain responsive Light and Dark layouts and reduced motion. | Chromium covers 1440 and 375 px in Light and Dark plus 768 px in Light. It tests keyboard navigation and focus return, reduced motion and overflow, and reports zero axe violations in the scanned states. Loading, status, and alert markup are checked by the picker tests or source review. |

[Picker tests](../frontend/src/features/library/PlaylistTrackPicker.test.jsx) · [Real playlist journey](../frontend/tests/real-social/playlist-track-picker.spec.js)

## Verification and limitations

Historical M43 reporting records 32 frontend tests, five PostgreSQL contracts, and one real-backend Chromium journey. The combined integration reran the focused picker, library, and discovery suites, five playlist contracts, and the real M43 journey. Its separate same-session scenario verified that making the artist profile private removes the artist's track from the public picker catalog while preserving owner access in Studio. Switching to a listener cleared the previous draft and removed the playlist add control. [Combined integration review](../../evidence/integration-m41-m43.nBU2wz/INTEGRATION_REVIEW.md) · [Combined playlist log](../../evidence/integration-m41-m43.nBU2wz/browser-social.log) · [Combined same-session log](../../evidence/integration-m41-m43.nBU2wz/browser-cross-ui-navigation.log) · [Historical picker desktop](../../evidence/m43/screenshots/picker-light-desktop.png) · [Combined Dark mobile](../../evidence/integration-m41-m43.nBU2wz/playlist-screenshots/picker-dark-mobile.png) · [Combined conflict capture](../../evidence/integration-m41-m43.nBU2wz/playlist-screenshots/picker-conflict.png)

Cross-browser, physical-device, and spoken screen-reader behavior remain unverified. The historical design review used the tracked guide, M24 captures, and mirrored HIG guidance. The live HIG, Liquid Glass Gallery, MotionSites, and Record Shelf pages were inaccessible during implementation. [Tracked design guide](APPLE_DESIGN_LANGUAGE.md)
