# M7 — public profiles, following and social discovery

## Baseline and delivery state

Started from clean fetched main `f62e1f1fd6b4274072c8ca2fe9a8ef6bf0cce296`,
which merges M6 PR #21 and all three M6 implementation commits. Branch:
`feat/frontend-m7-artist-social`. No existing remote M7 branch was found. The M6
release-audit document was read on its original branch; that unmerged audit-only
commit is not carried into this feature. No existing milestone was rebuilt.

Application scope is implemented and locally verified as recorded below. Full
GitHub delivery remains **PARTIALLY COMPLETE** until PR creation and hosted checks
can be confirmed. The branch/commit/push results are reported in the final chat;
no PR or hosted success is inferred from local tests. No merge is performed.

## Implemented and verified

- `/profiles/:username`: shareable public identity with actual display name,
  @username, biography, optional avatar and server-filtered social counts.
- Contextual sign-in; own-profile identification prevents self-follow controls.
  Follow/unfollow uses authenticated existing operations, pending states and an
  authoritative confirmation read, with scoped cache invalidation and explicit
  failures. Late responses cannot update a subsequent account.
- Shareable profile sections via `?section=uploads|credits|followers|following|activity`.
  Uploads are ownership; Credits is the existing artists M2M. Both explicitly
  request public published tracks. No artist type, verified badge, biography,
  track total or default identity is fabricated.
- Paginated public followers and following, linked profile rows, loading/empty/
  unavailable/error states and safe next-page handling. Private/inactive/
  restricted accounts follow backend visibility; no child content queries start
  if the parent public profile cannot be read.
- Public track-target activity and protected `/feed` with actual followed-account
  plus self activity, actor/target links and provided timestamps. Event authorship
  and filtering remain backend-owned. No inferred follow events or fake feed data.
- Discovery artists, artist/profile search results, track credits and comment
  authors link to canonical public profiles. Account links to public profile and
  Following activity; Discover also links to the feed. The floating global capsule
  is unchanged; profile section links are local content navigation.
- Profile track rows reuse M6 LibraryTrack, likes and Add to playlist, plus the
  single M5 play/queue controls. LikeTrack now consumes the full authoritative
  track already supplied by its parent instead of adding a metadata GET per row.
  Music mutations refresh scoped social queries alongside existing caches.
- Existing neutral theme tokens/type/spacing and glass navigation/dialogs remain.
  Profile content is flat. Avatar fallback can use a person symbol; existing
  music-cover fallback is unchanged. Long titles reserve play-control space,
  descriptions/names wrap, and tablet/mobile identity stacks at constrained widths.

## Necessary additive backend change

Track artist details previously had UUID/name/avatar_url, but users_retrieve
requires a username. Nonunique display names and optional image URLs cannot safely
resolve that identity. ArtistIdentitySerializer adds read-only username from the
existing visible User relation; generated schema/fingerprint and the existing
identity/visibility test are updated. No new entity, endpoint, mutation permission,
model migration or dependency. The API audit preceded implementation and records
this gap explicitly. See [capability audit](M7_CAPABILITY_AUDIT.md) and
[API mapping](M7_API_MAPPING.md).

## Fresh local verification

Commands are from frontend unless prefixed with root. Every number below is from
this M7 task, not historical M5/M6 reports. Logs are local `/tmp/nocta-m7-*.log`.

| Command                                                                                                                                                                             | Actual result                                                                                                                                                                                                                                                                                                                           |
| ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| npm run check                                                                                                                                                                       | Source/JSX validation, ESLint, Prettier, 126-operation contract check, 88 unit/component tests in 9 files and production build passed                                                                                                                                                                                                   |
| CHROMIUM_EXECUTABLE_PATH=/usr/bin/chromium node scripts/test-social-backend.mjs                                                                                                     | 9 passed: profile/credits/ownership/privacy, follower/following pagination, follow idempotence/self rejection, keyboard follow, authoritative counts/feed, M6 likes/playlist add, M5 playback/navigation, mobile/tablet/desktop themes/axe, 200% text, loading/network failure/retry; no redundant track-metadata reads on profile load |
| CHROMIUM_EXECUTABLE_PATH=/usr/bin/chromium node scripts/test-auth-backend.mjs                                                                                                       | 5 passed                                                                                                                                                                                                                                                                                                                                |
| CHROMIUM_EXECUTABLE_PATH=/usr/bin/chromium node scripts/test-library-backend.mjs                                                                                                    | 2 passed                                                                                                                                                                                                                                                                                                                                |
| CHROMIUM_EXECUTABLE_PATH=/usr/bin/chromium node scripts/test-track-backend.mjs                                                                                                      | 13 passed                                                                                                                                                                                                                                                                                                                               |
| CHROMIUM_EXECUTABLE_PATH=/usr/bin/chromium node scripts/test-playback-backend.mjs                                                                                                   | 9 passed                                                                                                                                                                                                                                                                                                                                |
| CHROMIUM_EXECUTABLE_PATH=/usr/bin/chromium node scripts/test-discovery-backend.mjs                                                                                                  | 10 passed                                                                                                                                                                                                                                                                                                                               |
| CHROMIUM_EXECUTABLE_PATH=/usr/bin/chromium npm run test:e2e                                                                                                                         | 44 passed                                                                                                                                                                                                                                                                                                                               |
| Root: pytest tests/test_accounts.py tests/test_auth_accounts.py tests/test_community.py tests/test_social_milestone.py tests/test_m31_contract.py tests/test_tracks_playlists.py -q | 217 passed; run with .env loaded safely through nocta.config.load_local_env and DJANGO_SETTINGS_MODULE=nocta.settings.test                                                                                                                                                                                                              |
| Root: uv run python scripts/export_openapi.py --check                                                                                                                               | Passed                                                                                                                                                                                                                                                                                                                                  |
| Root: uv run python scripts/export_api_reference.py --check                                                                                                                         | Passed                                                                                                                                                                                                                                                                                                                                  |
| Root: uv run ruff check apps/catalog/serializers.py scripts/frontend_integration.py tests/test_m31_contract.py                                                                      | Passed                                                                                                                                                                                                                                                                                                                                  |
| Root: uv run ruff format --check (same paths)                                                                                                                                       | Passed                                                                                                                                                                                                                                                                                                                                  |

Use UV_CACHE_DIR=/workspace/.cache/uv for root uv commands. Backend pytest runs
through the existing .venv interpreter and disposable PostgreSQL test database.
The native full ingestion/release suite is not claimed passed; existing
Bubblewrap/AppArmor runtime limitations remain.

The social runner extends the existing disposable fixture lifecycle. It seeds
public/private users, real Follow rows, ownership versus credit, and real
publication/like service events; synthetic MP3s exercise streaming without
bypassing the ingestion sandbox. It drops its unique database and cleans temporary
media/mail, and stops owned servers. No production data is changed. Failure tests
abort/delay then continue actual requests, never return fake backend bodies.
The social suite is added to the existing required frontend integration matrix;
FFmpeg fixture prerequisites are included, without disabling any checks.

Initial failures were investigated and corrected: unit accessible-name ambiguity,
a browser selector matching track and player headings before route completion,
and tablet 200% text overflow. Exact semantic labels/heading levels and responsive
layout were fixed; no assertions were removed or skipped. Existing assertions
that artists were noninteractive are updated to assert the new canonical routes.

## Design, accessibility and evidence

[Design audit](M7_DESIGN_AUDIT.md) records the pre-implementation composition and
Apple/NOCTA principles. External official Apple/gallery/video/MotionSites requests
were blocked with tunnel 403; accessible GitHub HIG mirrors were read. No claims
of viewing blocked sites, no pastel generated concept assets in production.

Actual Chromium viewports: 375, 768 and 1440px, light/dark, reduced motion and
200% text checks. Axe reported no violations in the tested profile surfaces.
The real follow flow uses keyboard Enter and focus assertions. Semantic section
links, native buttons, visible shared focus states, pressed follow state,
status/alert messages and shared material fallbacks remain. Profile content has
no new blur/motion. Existing shell tests cover increased contrast, reduced
transparency, forced colors and enlarged navigation.

18 real [screenshots](screenshots/m7/) cover public profiles with tracks in both
themes/all widths, public activity variants, followers, following state/feed,
loading and empty profiles. Representative desktop, mobile/tablet and feed images
were visually inspected. Long release names now stay clear of play controls;
missing profile images use a person fallback. Full-page captures include the
fixed dock at the viewport boundary; users scroll content past it normally.
Older milestone screenshot mutations produced by their regression runners are
restored to the clean baseline, not included in M7 delivery.

## Implemented but not fully externally verified

Hosted Actions results, PR metadata/reviews and physical devices remain unverified.
GitHub GraphQL PR lookup returned Forbidden during this task. Tool discovery found
no alternate authenticated GitHub connector; Git transport is tested separately.
The feature branch was pushed successfully and its remote SHA was independently
checked with git ls-remote. After push, gh pr create returned
`Post "https://api.github.com/graphql": Forbidden`; gh run list returned Forbidden
for the branch-filtered Actions REST request. No PR creation, required-check
conclusion or hosted success is confirmed. Manual PR creation link:
<https://github.com/farazcodeX/NOCTA/pull/new/feat/frontend-m7-artist-social>.
The proposed PR description and full local evidence are reflected in this report;
no merge was performed.

## Capability limits and deliberate deferrals

No separate Artist entity, artist-status/verification badge or public email/quota.
These are not exposed by the public profile contract. No backend expansion is
proposed because supported user-backed profiles cover the actual music identity.
No synthetic follow events: Activity requires a track or playlist target, and
public user activity intentionally excludes playlist events. No notification
product, profile editing UI, personalization or additional milestone scope.

Existing M5 queue cap, session-bound ticket throttles, renewal gaps and lack of
gapless playback remain. Browser reload intentionally signs out because tokens
are memory-only. No new credentials in persistence. Usernames are stable API
identifiers used in links, with Unicode letter/number support and encoded paths.
No claim about a future username-renaming feature.

Safari/Firefox, screen readers, physical mobile hardware, long-duration listening,
production load and hardened audio ingestion were not validated in this task.
Numbered pagination can shift under concurrent new activity; the backend's optional
signed cursor mode remains available but is intentionally not introduced here.
No optional capability is simulated to conceal these boundaries.
