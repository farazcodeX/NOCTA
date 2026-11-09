# Milestone 3 — tracks, library and playlists verification report

Starting branch `feat/milestone-2-auth-accounts`, commit `52085838faaeee4e8db94913471483966d7c66ec`. Implementation branch `feat/milestone-3-tracks-playlists`. The final implementation commit and confirmed push result accompany this committed report in the delivery message. Historical M0/M1/M2 branches are preserved.

## Inspection and scope assessment

Reviewed the M0 product/system/database/API/audio/security/decision/roadmap/assumption documents and M2 authentication/profile/report against actual Django settings, models, migrations, policies, serializers/views, admin, logging and test infrastructure. The backend already contained catalog and legacy media/social code; it was improved rather than replaced. User/JWT sessions, account middleware, dependency pins and domain boundaries remain intact.

Existing normalized Track.artists and Playlist.collaborators M2M relationships and PlaylistItem were appropriate. No duplicate Artist/Profile/User, role table or taxonomy subsystem was needed. Main gaps were ready-media publication validation, first-publication timestamp, explicit own-library/profile routes, stronger write-time policy checks, incremental ordered membership, deletion compaction and safe catalog administration.

## Implementation

Track metadata CRUD stays under `/api/v1/tracks/`. Title/description/genre/tags/artists/visibility/status validation is bounded; genre and tags normalize on new API writes. Owner, moderation/deletion, duration, audio state and publication time cannot be forged by client input. Existing verified-creator rule remains403 for unverified metadata creation. Artist credits are attribution, never edit rights; hidden/inactive credits are omitted from output and artist filters. Rich credit roles/claims and controlled Genre/Tag tables remain explicitly deferred, consistent with the initial blueprint.

Publishing through existing PATCH/PUT or new POST publication requires verified active owner, eligible track and existing AudioAsset.state=ready. Missing/unready assets produce400; metadata creation never creates audio bytes/assets/playback data. Public reads also require ready published metadata and suppress inconsistent legacy rows. New first published_at is retained across unpublish/republish. Duration/audio_state remain existing nullable read-only projections. File validation/availability is an existing/future media responsibility, not falsely implemented here.

Personal `me/tracks/` and `me/playlists/` intersect all filters with authenticated ownership. Foreign owner parameters never switch identity. Profile-track lists respect private/inactive profiles, while explicitly public tracks retain independent public visibility. Responses include private,no-store. Basic typed metadata filters/search conventions are reused, not an advanced discovery engine.

Playlist CRUD preserves owner/editor/viewer separation. Existing collaborators are real normalized editor grants; they may edit membership/order only. Ordinary viewers cannot write; editors cannot change metadata, visibility, ownership, collaborators or deletion. A private parent never grants private-track access. Reads filter before counts/pagination and return dense visible positions rather than gaps revealing hidden memberships.

Existing PUT items remains complete-order replacement. New GET/POST/PATCH/DELETE support paginated ordered entries, append/insert, move and remove using revision. Each accepted mutation increments revision atomically; stale409, duplicate/invalid/over-limit/unavailable/position errors400. Max1000 distinct tracks. Surviving membership UUIDs and addition timestamps remain stable. Incremental positions refer to the editor's visible subset and preserve hidden relative order. Full PUT may remove hidden entries by omission, preserving established behavior.

Services lock actor→sorted tracks→sorted playlists and recheck authorization/state. PostgreSQL FOR NO KEY UPDATE serializes metadata writes without blocking deferred FK existence checks; primary keys are immutable. Track soft deletion removes memberships, compacts order and increments affected revisions. Surviving positions update in a disjoint positive range then densely update; extreme legacy int32 positions use safe descending-distance/ascending-position updates. It never deletes other tracks. Parent soft deletion preserves tracks and hides the playlist. Existing audio cleanup signals remain unchanged.

Artwork uses the existing bounded multipart JPEG/PNG/WebP validator/private image routes; arbitrary URL/path input is rejected, not fetched. No new image/media storage system. Admin is useful read-only review with ownership/state/readiness/search/filters/ordered inline items; unrestricted model editing is deliberately removed so it cannot bypass publication, ordering or moderation services.

## Database and upgrade

Only new migration `catalog.0003_track_published_at_and_more`:

- Nullable read-only Track.published_at.
- Historical published rows backfilled from created_at, explicitly an approximation because the actual historical publication instant is unknown.
- Track/Playlist `(owner,-created_at,id)` indexes.
- Nonempty-title and valid visibility CHECKs for both models; valid Track status CHECK.

No new table, identity change, historical migration rewrite, database reset or owner/credit/collaborator/order rewrite. Existing FK/unique/nonnegative-position constraints remain. Readiness is a transactional cross-table service invariant, not a fabricated SQL CHECK or file validator. Serializer whitespace/normalized-label rules are stronger than the basic DB empty-title CHECK.

Before applying constraints, inspected the actual development database: zero empty titles or invalid status/visibility values. Bootstrap applied0003 successfully and preserved the cache table. A scratch PostgreSQL upgrade used the M2 migration state, seeded two Users/profile data, an AuthSession, an existing published Track with artist relation/raw genre/tags, a Playlist/collaborator/revision7 and ordered membership, then migrated to M3. Assertions confirmed all seeded data/relations/revision/order survived, timestamp backfill equaled original creation time, and new constraints/index existed. Raw legacy genre/tags were deliberately preserved; normalization applies to API writes, and arbitrary ORM-written legacy labels may require separate reviewed cleanup. Only the scratch database created for verification was dropped.

## Changed files

| File | Purpose |
|---|---|
| README.md | Current catalog entry point/docs/rollout links |
| apps/catalog/models.py | Publication timestamp, owner-order indexes, DB constraints |
| apps/catalog/migrations/0003_track_published_at_and_more.py | Additive migration and explicit historical timestamp approximation |
| apps/catalog/policy.py | Shared public ready-media visibility gate |
| apps/catalog/serializers.py | Metadata/artist validation, hidden-credit serialization, new publication/item schemas, additive timestamps |
| apps/catalog/filters.py (new) | Typed owner/artist/state/visibility/genre filters with credit-privacy checks |
| apps/catalog/services.py (new) | Atomic ownership/publication/membership/collaboration/deletion services and FK-compatible locks |
| apps/catalog/views.py | Service-backed CRUD, library/profile/publication and incremental item operations, no-store responses |
| apps/catalog/admin.py | Read-only state/owner/media/playlist/membership review |
| nocta/urls.py | Own-library and profile-track route registration |
| nocta/settings/base.py | Explicit TrackStatusEnum schema name to resolve status-choice collision |
| scripts/smoke.py | Existing media smoke now creates draft, then publishes after its existing worker reports ready |
| tests/test_catalog.py | Retain existing cases/assertions; add readiness rejection and valid published metadata prerequisites |
| tests/test_tracks_playlists.py (new) |60 catalog ownership/privacy/lifecycle/order/concurrency/query cases |
| docs/TRACKS_AND_LIBRARY.md (new) | Track/library contract, lifecycle, scope and examples |
| docs/PLAYLISTS.md (new) | Roles, item ordering/revisions/privacy and API examples |
| docs/API_SPECIFICATION.md | Implemented M3 inventory/addendum |
| docs/DATABASE_DESIGN.md | Actual schema, locking and retention changes |
| docs/DEVELOPMENT_ROADMAP.md | M3 completion and M4 boundaries |
| docs/SECURITY_AND_RELIABILITY.md | Actual catalog privacy/concurrency controls and limits |
| docs/MILESTONE_3_REPORT.md (new) | This assessment and verification evidence |

Account/auth/session code, audio/stream/FFmpeg code, social/moderation code, dependency declarations/lockfiles and historical migrations are unchanged. No secret, media file, console-mail log, generated schema or scratch database is committed.

## Baseline compatibility and test-fixture changes

Before modification, `.venv/bin/python scripts/check_backend.py` reproduced **185 passed, 0 failed, 0 skipped** (24.61s), with lint/format, DB checks, migration drift and strict OpenAPI passing. Direct interpreter invocation uses the same runner as the requested uv command; final verification used uv explicitly.

The new required gate conflicts with two original `test_catalog.py` fixtures: one expected publishing metadata without any asset to succeed, and one labeled a track public/published with no ready metadata. All original test cases and original assertions were retained. The CRUD test now additionally asserts400 before publication, then supplies a ready-asset metadata prerequisite before the existing200 assertion. The playlist case receives the same valid-public prerequisite. These fixtures create no fake file/stream; they test the declared metadata boundary only. Original authentication/session tests are unchanged. The existing HTTP media smoke sequence was similarly corrected, with all media assertions retained; that full Docker media smoke was not executed in this milestone.

An initial concurrency run found a two-owner deletion deadlock. Shared dummy storage keys were corrected to per-track keys matching the real storage invariant, but the remaining failure proved that was not the complete cause. Tracing commit-time deferred FK checks identified the strong row-lock cycle. No-key-update metadata locks and in-place deletion compaction removed it. Before adding the final rollback case, the 59-case catalog suite passed three consecutive runs, including real concurrent edits, append-vs-delete and two-owner deletes; no retry wrapper or weakened assertion hides a deadlock.

## Final commands and evidence

Final canonical command:

```bash
UV_CACHE_DIR=/workspace/.cache/uv uv run python scripts/check_backend.py
```

Runner reads local connection configuration, explicitly chooses test settings and executes:

```bash
python -m ruff check .
python -m ruff format --check .
python manage.py check --database default
python -m pytest --ds=nocta.settings.test -q
python manage.py makemigrations --check --dry-run
python manage.py spectacular --file <runner-temporary-directory>/openapi.yaml --validate --fail-on-warn
```

**245 passed, 0 failed, 0 skipped** (27.20 s): 185 retained baseline cases + 60 new. Ruff passed; 89 Python files formatted; Django/database checks passed; no migration drift; strict schema validation passed. The schema warning seen during development was fixed by an explicit enum name, not suppressed.

Additional executed commands:

```bash
DJANGO_SETTINGS_MODULE=nocta.settings.test .venv/bin/python manage.py spectacular --file /tmp/nocta-m3-baseline.yaml --validate --fail-on-warn
DJANGO_SETTINGS_MODULE=nocta.settings.development .venv/bin/python manage.py makemigrations catalog
.venv/bin/python scripts/bootstrap.py
DJANGO_SETTINGS_MODULE=nocta.settings.test .venv/bin/python manage.py spectacular --file /tmp/nocta-m3-final.yaml --validate --fail-on-warn
.venv/bin/python manage.py runserver 127.0.0.1:8004 --noreload
```

Scratch upgrade used MigrationExecutor targets at catalog0002/accounts0002 and the other M2 leaves, seeded historical model data, then `manage.py migrate --noinput` and current-model assertions. Real PostgreSQL only; no SQLite substitute. Real-JWT urllib HTTP smoke against the fresh server checked draft creation/no fabricated media, publish rejection, own-library isolation, playlist insert/move/privacy, collaborator denial, deletion compaction and stale revision409. Disposable accounts were deactivated; the smoke server/log were cleaned up after validation.

Parsed baseline/final OpenAPI retained **all 70 existing operations**; all 19 checked auth/session/profile operation definitions were identical. Four new paths (own tracks,own playlists,profile tracks,publication) and four additional methods on the existing items path were added. Existing 68 documented method/path compatibility check passes. Detailed inventory, permissions, error structures and JSON examples are in the two new API guides; account endpoints are not redesigned.

Read performance:25 tracks with artist relations return a 20-item page within 4 queries (forced authentication excludes JWT lookup cost);1000-item playlist page2/size100 returns correct dense positions/count within 5 queries. A temporary real PostgreSQL trigger also rejected an insert after membership replacement began; the test verified rollback preserved all original membership UUIDs, order, dates and revision, then removed the trigger/function. No list N+1 was hidden behind mocks. Inspected a real small-dataset owner-list EXPLAIN: planner chose sequential scan+sort, so no measured index speedup is claimed. Index existence/constraint enforcement were verified on PostgreSQL. No load/soak benchmark was performed.

## Remaining work and stop condition

M3 metadata/library/playlists are complete for this verified environment. M4 still needs explicit approval and media-hardening work: staging/isolation, format validation, actual-byte accounting, processing recovery, private storage/delivery and operational evidence. Preexisting media code is preserved, not newly delivered or certified here. Artwork retention/quotas, rich credit consent/roles, controlled taxonomy, hard purge/retention, restoration and public-sharing grants remain deferred.

Direct ORM writes outside services can bypass cross-table readiness/normalization. Legacy inconsistent publications remain stored but hidden publicly; approximation timestamps and raw legacy labels are documented. Playlist list responses retain full visible UUID arrays for compatibility and can be large; the new item endpoint is paginated. Hard purge/account erasure and new writers must respect lock/retention rules. Read-only admin is an intentional security change; audited moderation stays separate. No production load, deployment, CDN/object storage or full-media HTTP claim is made.

Historical branches remain unchanged, working tree is clean after the implementation commit, and the branch is pushed as confirmed in the final handoff. **Stop after Milestone 3. Milestone 4 has not been started.**
