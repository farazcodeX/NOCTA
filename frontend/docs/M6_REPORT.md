# M6 personal library, likes and playlist management

## Status and baseline

**PARTIALLY COMPLETE** for the full delivery contract: application functionality
and local validation are delivered, but GitHub API access is blocked, preventing
PR creation and hosted workflow inspection. The inaccessible external design
references are recorded explicitly in the design audit. This is not a production
release approval or a claim that all requested external validation occurred.

Fetched origin/main before edits: clean HEAD and remote main both
`0e092ffe8588fef444fea3b0f744fe379310b3b8` (M5 merge). No M6 work was present.
Branch: `feat/frontend-m6-library-playlists`. Existing checkout used; no worktree,
reset or history rewrite. Final delivery commits are reported in the chat and
`git log origin/main..HEAD`.

## Implemented

- Protected `/library`: paginated liked tracks and owned playlist collection,
  creation entry point, loading/empty/error states, explicit pagination.
- `/playlists/:playlistId`: visibility-filtered detail and dense visible ordered
  items, with real track metadata and existing play/queue actions.
- Like/unlike on track detail and Library/playlist rows using social.liked; cache
  invalidation keeps saved collections and track detail consistent.
- Create/edit title, description, public/private visibility and optional bounded
  JPEG/PNG/WebP artwork. PATCH omits unchanged values. Unsaved changes require
  discard confirmation. Pending actions prevent duplicate submissions.
- Authenticated private playlist artwork uses raster blobs with URL cleanup;
  public artwork stays on the trusted API origin. No credentials in image URLs.
- Owner-confirmed soft deletion removes the playlist, not its tracks.
- Owner/editor incremental item add/remove/reorder. Picker selects real editable
  collections; existing membership is disabled. Named up/down buttons work with
  keyboard and touch. No whole-playlist replacement, hidden UUID fabrication or
  optimistic positional mutation. After 409 the authoritative state is refetched
  and the user explicitly reviews/retries the intended action.
- Read-only public viewers never see write controls; editors get item controls,
  not owner metadata/deletion controls. Backend still authorizes each write.
- Global M5 player remains the single audio owner. Play, queue and cross-route
  continuity work from Library. Playlist play resolves the authorized order and
  enqueues up to the existing 100-track queue limit, labelled explicitly for
  longer collections. No player rewrite, new dependency or credential persistence.
- Library is added to the existing floating capsule; compact styling preserves
  44px targets and avoids overflow at 200% text size. No sidebar/bottom tabs.

New components are under `src/features/library/`; shared components/tokens and
M5 controls remain. Query keys include the session scope. Session transitions
clear the shared query cache and keyed feature roots discard mutation/form state;
late saves cannot navigate a subsequent account.

## Contracts and backend justification

See [API mapping](M6_API_MAPPING.md) for methods, payloads, limits, query keys,
pagination and errors. Actual operations include me_likes_list,
tracks_like_update/destroy, me_playlists_list, playlists_list/create/retrieve/
partial_update/destroy, playlists_items_list/create/partial_update/destroy,
playlists_artwork_retrieve and tracks_retrieve, through the existing auth client.
Collaborator update is exercised only by the isolated role test, not exposed as
product UI. Full-replacement PUT is deliberately unused.

The only backend application change adds `can_edit_items` to Playlist responses
with a correlated editor-membership Exists annotation. The old response lacked
any way to distinguish an editor from a public viewer. This narrowly scoped
contract gap blocked correct frontend permission controls. No permission rule,
write endpoint, database schema, migration or collaborator identity exposure was
added. Generated OpenAPI and operation fingerprint were regenerated from source.

## Design, accessibility and screenshots

See [design audit](M6_DESIGN_AUDIT.md) for the nine source groups, actual access
failures, citations and concrete decisions. GitHub Apple design references were
read; direct Apple/video/gallery/MotionSites requests were blocked by proxy 403.
Those sites were not viewed. NOCTA's neutral themes, typography, material
fallbacks and existing motion remain. New content surfaces are opaque; dialogs
reuse the shared functional material. Native dialog focus trapping/return, labels,
pressed states, status/alert feedback and reduced-motion rules are retained.

[Real screenshots](screenshots/m6/) cover dark/light Library, liked tracks,
playlist collection, mobile Library/player, dark/mobile playlist detail, create,
edit, picker, reorder and empty Library. Captures use disposable real backend
fixtures, not production or invented responses. The browser journey checks mobile
horizontal overflow and axe on both tested theme surfaces. Images were visually
inspected; the empty capture was corrected to wait for actual empty collections.

## Local validation

Commands run from frontend unless stated otherwise. Current passing counts are
reported in the final chat; test logs are local `/tmp/nocta-m6-*.log`, not bundled
production data. Tests intentionally mutate only disposable databases.

| Check                                       | Result                                                                                                                                                                                                                        |
| ------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| npm run check                               | 77 tests in 8 files; source validation, ESLint, Prettier, 126-operation contract check and production build passed                                                                                                            |
| test-library-backend.mjs                    | 2 real journeys passed: owner CRUD, artwork upload, likes, conflict refresh, item ordering/removal, playback continuity, theme/mobile axe; editor/viewer restrictions, private-track rejection and JSON DELETE stale revision |
| Root pytest catalog/playlists/social        | 116 passed, including read-only capability/revocation checks                                                                                                                                                                  |
| test-auth-backend.mjs                       | 5 passed                                                                                                                                                                                                                      |
| test-discovery-backend.mjs                  | 10 passed                                                                                                                                                                                                                     |
| test-track-backend.mjs                      | 13 passed                                                                                                                                                                                                                     |
| test-playback-backend.mjs                   | 9 passed; existing M5 regression                                                                                                                                                                                              |
| npm run test:e2e                            | 44 passed after fixing four-destination enlarged-text navigation; assertions retained                                                                                                                                         |
| Generated backend contract/reference checks | Passed; no migration required                                                                                                                                                                                                 |
| Ruff on affected Python files               | Passed                                                                                                                                                                                                                        |

The real auth, discovery and track integration regression runners also passed:
5, 10 and 13 tests respectively. Initial browser failures were diagnosed:
full reload intentionally loses the memory-only session, exact accessible name
needed correction, and the new fourth navigation destination needed compact
spacing. The tests now use SPA navigation, wait for authoritative states and keep
all assertions. No failing behavior was hidden through skips or relaxed assertions.

## Limitations and outstanding delivery

GitHub API requests to api.github.com return Forbidden. CLI authentication status
also fails in this environment; that does not imply Git transport is unavailable.
Push and PR results are reported only when confirmed. No merge is performed.
Hosted CI cannot be called passing without inspecting its actual results.

No collaborator-management product UI (not required for core M6), drag-only
reordering, personalization or unrelated milestone work. The picker filters
visible playlist pages by explicit capability, so large public catalogs may need
Load more before an editor playlist appears. Per-item track metadata requests
increase request volume. Metadata follows the backend's last-write semantics;
only membership writes carry revisions. Queue remains limited to 100 tracks.

Physical devices, Safari/Firefox and screen-reader testing remain unverified.
M5 ticket renewal may have audible gaps and retains ticket throttling limits.
Native audio ingestion and the complete hardened release suite still need a
Bubblewrap/AppArmor-capable runtime: onboarding recorded 403 passing backend tests
and 44 audio-dependent failures because this environment cannot create the UID
map. The synthetic playback fixtures verify streaming, not hardened ingestion.
No sandbox protections were bypassed or application tests disabled.
