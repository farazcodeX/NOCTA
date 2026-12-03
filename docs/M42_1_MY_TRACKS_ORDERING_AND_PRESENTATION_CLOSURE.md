# M42.1 — My Tracks Ordering and Presentation

**M42.1 CLOSED — VERIFIED**

Implementation was committed locally as `f192dc76112b8651625d4443b6aff81a379c70df` after independent validation of its staged candidate. The combined integration evidence in this report comes from the earlier working tree on `feat/frontend-m41-artist-profile-editor` at baseline `7901bb998267d2a002f53366d9a92f36721b991a`. [Independent validation record](M41_M43_COMMIT_PLAN.md#execution-record)

## Scope and implementation

Explicit oldest-first and newest-first ordering on `/api/v1/me/tracks/` now break creation-time ties with ascending `id`. Default newest-first remains `-created_at, id`. The existing public-profile ordering backend and API response fields are preserved. The inline Return to My Tracks link gets a persistent underline and keeps the existing keyboard focus ring. [Approved implementation brief](../../../attachments/70f3ca09-60df-4fb1-8e59-7bd2019a0c03/Pasted%20text.txt)

Implementation is in [catalog views](../apps/catalog/views.py) and the shared M42 [UploadPanel](../frontend/src/features/studio/UploadPanel.jsx) and [Studio styles](../frontend/src/styles/studio.css). The focused regression is in [catalog tests](../tests/test_tracks_playlists.py). The shared [Studio browser spec](../frontend/tests/real-creator-studio/track-discovery.spec.js) adds the explicit appearance matrix.

## Original acceptance criteria and evidence

| Criterion | Current evidence |
| --- | --- |
| Preserve default order and make both explicit timestamp directions deterministic. Verify page boundaries, counts, links, search, filters, ownership and privacy on PostgreSQL. | The tied-timestamp regression asserts the exact sequence of 16 results over pages of 12 and 4 for each order mode. Fourteen tracks share a timestamp, with one older and one newer entry. Exact sequence and lengths establish that every expected ID appears once. The existing owned-track and public-profile cases also passed. |
| Keep public-profile ordering and visibility behavior and retain the API contract. | The regression and existing profile test cover the public list and privacy. Source inspection confirms the standard DRF backend on the public-profile view. The OpenAPI, API reference, and frontend contract checks passed. |
| Underline the inline editor return link persistently and preserve keyboard focus without changing layout. | Chromium checks computed underline and keyboard focus for the link in both appearances. The scoped rule only changes text decoration. |
| Cover Light and Dark at 1440 and 375 px with real artwork, search focus, sort/filter controls, empty results, editor return and delete dialog. | Four Chromium cases passed. They verify artwork loads, controls fit without horizontal overflow, Escape restores dialog-trigger focus, and Dark survives navigation and reload. The scanned states had zero axe violations. |

## Verification and limitations

Historical M42.1 evidence records three PostgreSQL tests, 13 focused frontend tests, and five Chromium cases including the original M42 journey. The combined run reran the three relevant PostgreSQL checks and the five Studio browser cases, of which four cover the explicit appearance matrix. [Combined integration review](../../evidence/integration-m41-m43.nBU2wz/INTEGRATION_REVIEW.md) · [PostgreSQL log](../../evidence/integration-m41-m43.nBU2wz/postgres.log) · [Studio browser log](../../evidence/integration-m41-m43.nBU2wz/browser-studio.log) · [Historical Dark mobile capture](../../evidence/m42-1/screenshots/my-tracks-dark-375.png) · [Combined Dark mobile capture](../../evidence/integration-m41-m43.nBU2wz/studio-screenshots/my-tracks-dark-375.png) · [Combined Light desktop capture](../../evidence/integration-m41-m43.nBU2wz/studio-screenshots/my-tracks-light-1440.png)

The tie-breaker orders a stable result set. Concurrent inserts or deletes can still shift offset pages. Cross-browser, physical-device, and spoken screen-reader behavior remain unverified.
