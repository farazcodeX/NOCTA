# M8 — Notifications and Activity Center

## Implementation

M8 extends approved M7 main `c6c8d11` (PR #23, design commit `0d7fc4d`) on
`feat/frontend-m8-notifications`. No merge, reset or rebase is performed.
The backend capability audit was written before notification implementation.

A protected `/notifications` page provides real actor identity/avatar, action,
related music/artwork, timestamp, explicit read/unread status, server-side status
and category filters, pagination, individual read, read-on-open and mark-all-read.
The existing navigation popover contains its entry and count; the existing trigger
has a restrained unread dot and accessible description. Capsule geometry and the
approved palette/materials/player/queue/screens remain unchanged.

Existing persistent follow/like/comment/repost notifications, policy, unread count,
individual reads and atomic ID-bulk operations are reused. Added: publication
notifications for followed artists' tracks/playlists, playlist FK and target
constraint, recipient/unread index, display metadata, validated filters,
server-timestamp counter cutoff and owned mark-all operation. Existing bulk-ID
behavior remains compatible. Strict OpenAPI, API inventory and generated plain
JSON operations are regenerated from Django; no invented frontend operations.

Publication alerts derive from a newly created real Activity inside the existing
catalog transaction, with activity/recipient deduplication keys and batched inserts.
No historical backfill or repeat alert for an already-recorded publication.
There are no reply relationships, playlist-interaction events, browser push or
promotional producers; these are deliberately not fabricated. Other followed
activity remains in the existing Following feed, linked from the center.

## Synchronization and security

The navigation owns a shared TanStack Query counter poll every **60 seconds**.
It is enabled only for an authenticated, online, visible document. No background
polling, anonymous requests or additional services. The center reads the same
counter query, forces a fresh count on opening, refreshes on focus, and refreshes
its current list after count updates. Confirmed writes invalidate scoped lists
and count; an existing in-flight list refetch is not restarted by that count update.
This is periodic polling, not real time.

No optimistic read state/count is presented as confirmed. Pending writes lock
repeated actions, failures keep navigation in the center and explain recovery,
and 404 refreshes the policy-filtered list. Mark-all uses the server count's as_of
cutoff, regardless of displayed filter; newer events remain unread. Read state
persists in PostgreSQL. Credentials intentionally remain memory-only: refresh
requires signing in again under the existing auth design, after which read state
is retrieved from the backend. No localStorage credentials or second auth system.

Every notification query starts with recipient ownership and existing active/
public/moderation/current-interaction policy. Publications additionally require
that the recipient still follows the actor and the content remains public.
Recipient and actor FKs, target-kind checks, no-self constraint and unique keys
protect integrity. Rows eagerly load actor/track/comment/playlist, preventing
per-notification profile/target lookups. Deleted references cascade; unavailable
objects are omitted, and a stale read returns 404 rather than leaking metadata.

Query keys include session scope; Environment already cancels/clears on session
boundaries, and read mutation completion checks scope before invalidation or
navigation. A later account cannot display a previous account's inbox response.
No email, credentials or private comment body is included in notification payloads.

## Previous milestone integration

M5 retains the same mounted PlayerProvider/audio element/queue. Notification
navigation uses React Router; browser tests compare active audio source across
profile and comment destinations. M6 uses existing like/playlist endpoints and
playlist pages. M7 follows/profiles/Following remain intact. The Track page gains
only a policy-backed linked-comment section when an explicit comment query is
present, so even an older paginated comment has a direct destination.

## Verification

Frontend commands run from `frontend/`; Playwright runners use
`CHROMIUM_EXECUTABLE_PATH=/usr/bin/chromium`. These are fresh M8 runs, not M7 counts.

| Command                                                    | Result                                                                                                      |
| ---------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------- |
| `npm run check`                                            | Passed source validation, ESLint, formatting, generated contract check, **95 unit tests**, production build |
| `node scripts/test-notifications-backend.mjs`              | **10 passed** against real isolated Django/PostgreSQL                                                       |
| `node scripts/test-social-backend.mjs`                     | **9 passed**                                                                                                |
| `node scripts/test-library-backend.mjs`                    | **2 passed**                                                                                                |
| `node scripts/test-playback-backend.mjs`                   | **9 passed**                                                                                                |
| `node scripts/test-track-backend.mjs`                      | **13 passed**                                                                                               |
| `node scripts/test-discovery-backend.mjs`                  | **10 passed**                                                                                               |
| `node scripts/test-auth-backend.mjs`                       | **5 passed**                                                                                                |
| `npm run test:e2e`                                         | **48 passed**                                                                                               |
| Selected backend pytest call below                         | **226 passed**                                                                                              |
| `.venv/bin/python scripts/check_backend.py`                | Ruff, formatting, Django system/database checks passed; full pytest **413 passed, 44 failed**               |
| Full pytest on isolated clean main `c6c8d11`               | **404 passed, same 44 failed**, no new failing identifiers                                                  |
| Django `makemigrations --check --dry-run`                  | No changes detected                                                                                         |
| `.venv/bin/python scripts/export_openapi.py --check`       | Strict canonical schema matches                                                                             |
| `.venv/bin/python scripts/export_api_reference.py --check` | Inventory matches                                                                                           |

The six previous real integration suites total **48 passing tests**; M8 adds ten
browser journeys. The new unit tests verify destination encoding, server filters,
loading/error/empty recovery, pending-write deduplication, server cutoff use,
anonymous suppression and foreground-only polling/logout. Backend tests cover
recipient/actor mapping, filters, ordering, owned read-all and cutoff races,
foreign/anonymous access, idempotence, transaction rollback, private/unfollowed and
deleted targets, pagination and a bounded query count for 12 rows.

M8 browser journeys create a real follow, like, repost and comment, then test
received alerts, confirmed read state/counts, profile and comment destinations,
unchanged active audio, and persistence after a document reload and new sign-in.
Track and playlist publication are actual API writes against a ready-audio fixture.
An unavailable-target race delays the real read until content becomes private;
the real server returns 404. Other network failures abort and retry real requests.
Rapid double-clicks produce one write. All six width/theme combinations run axe,
page loading, filters, incremental loading, individual/all reads and 200% text
without horizontal overflow. State screenshots use normal text size; the overflow follow-up also captures
200% text at all six width/theme combinations.

The full backend failures reproduce on untouched main, including the Bubblewrap
UID-map preflight error. No sandbox or assertion was disabled. This full gate and
hosted CI remain unverified/blocked, not silently waived; see M8_RELEASE_AUDIT for
all 44 failure identifiers and the baseline comparison.

Selected backend command, from repository root:

```sh
.venv/bin/python - <<'PY'
import os
from nocta.config import load_local_env
load_local_env('.env')
os.environ['DJANGO_SETTINGS_MODULE'] = 'nocta.settings.test'
import pytest
raise SystemExit(pytest.main([
    'tests/test_notifications_m8.py', 'tests/test_social_milestone.py',
    'tests/test_tracks_playlists.py', 'tests/test_accounts.py',
    'tests/test_auth_accounts.py', 'tests/test_community.py',
    'tests/test_m31_contract.py', '-q',
]))
PY
```

## Evidence and limits

**48 actual screenshots** live in `frontend/docs/screenshots/m8/`.

| State       | Mobile light                                      | Tablet dark                                      | Desktop light                                       |
| ----------- | ------------------------------------------------- | ------------------------------------------------ | --------------------------------------------------- |
| Unread      | [375px](screenshots/m8/375-light-unread.png)      | [768px](screenshots/m8/768-dark-unread.png)      | [1440px](screenshots/m8/1440-light-unread.png)      |
| Read        | [375px](screenshots/m8/375-light-read.png)        | [768px](screenshots/m8/768-dark-read.png)        | [1440px](screenshots/m8/1440-light-read.png)        |
| Empty       | [375px](screenshots/m8/375-light-empty.png)       | [768px](screenshots/m8/768-dark-empty.png)       | [1440px](screenshots/m8/1440-light-empty.png)       |
| Filtered    | [375px](screenshots/m8/375-light-filtered.png)    | [768px](screenshots/m8/768-dark-filtered.png)    | [1440px](screenshots/m8/1440-light-filtered.png)    |
| Navigation  | [375px](screenshots/m8/375-light-entry.png)       | [768px](screenshots/m8/768-dark-entry.png)       | [1440px](screenshots/m8/1440-light-entry.png)       |
| Destination | [375px](screenshots/m8/375-light-destination.png) | [768px](screenshots/m8/768-dark-destination.png) | [1440px](screenshots/m8/1440-light-destination.png) |

The six `{width}-{theme}-200-percent.png` captures document enlarged text after
the hosted-CI overflow fix, including [375px light](screenshots/m8/375-light-200-percent.png).

Both themes exist at every size, using the same filename convention. Also inspect
[publication alerts](screenshots/m8/music-publications.png),
[linked comment](screenshots/m8/destination-comment.png),
[playlist](screenshots/m8/destination-playlist.png),
[profile](screenshots/m8/destination-profile.png),
[loading](screenshots/m8/375-loading.png) and [error](screenshots/m8/375-error.png).

These screenshots use isolated
PostgreSQL, real Django authentication/services/HTTP and synthetic fixture audio.
Loading/failure tests delay/abort requests and then continue actual requests;
no integration test substitutes fabricated response bodies. M7 evidence folders
are preserved. See M8_DESIGN_AUDIT for the fixed visual rules and M8_API_MAPPING
for exact operations.

Linux system Chromium is the available browser. Physical iPhone/Android, Safari,
Firefox and other operating systems are not claimed verified. Prior official
Firefox/WebKit downloads returned 403; no browser parity is inferred from viewport
sizes. No new live reference/video inspection or native Apple shader is claimed.
Hosted CI and GitHub PR status are recorded in the release audit after delivery.

Deployment requires the new normal Django social migration and frontend build;
no new environment variable, secret, dependency, Redis, Celery or socket service.
Publication fanout is O(followers) synchronous transactional work, though inserts
are batched at 500; very large audiences warrant a future durable delivery queue.
The existing page-number pagination is not a frozen event-stream snapshot.
