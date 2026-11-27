# Notification preferences audit

## Existing lifecycle

`apps/social/models.py` stores recipient, actor, kind, target references,
deduplication key, created/read timestamps and dismissal state. In
`apps/social/services.py`, follow notifies the follow target. Like, repost and
comment notify the track owner. Track and playlist publication notify active
followers through batched inserts. Both paths run synchronously inside the
source action transaction. Inbox delivery is a database row. There is no
notification worker, mandatory in-app account notice or external channel.
M13 account verification and password recovery are separate transactional mail.

| Preference | Existing inbox category | Events |
| --- | --- | --- |
| Social activity | social | follow, like, repost, comment |
| New music | music | publish_track, publish_playlist |

The authenticated notification API in `apps/social/notification_views.py` uses
recipient-owned queries and private, no-store responses. GET notifications/
returns paginated rows newest first, optionally filtered by status or category.
GET notifications/unread-count/ returns count and as_of. GET notifications/{id}/
returns a visible row. POST to that path returns the row after marking it read.
DELETE dismisses a recipient-owned row and returns 204. POST notifications/read/
takes ids and returns a count of changed rows. POST notifications/read-all/
takes a before cutoff and returns the count. Actor/target policy and existing
actions continue to determine inbox visibility.

## Design checkpoint

Account is already reachable from the shell and contains profile destinations,
verification status and sign-out. Appearance and settings in the shell controls
device appearance. Add Notification preferences directly below Account details,
with a single flat group and two rows. Reuse NOCTA's switch shape, touch target,
focus ring, typography, divider and spacing tokens. Each row names the category
and describes its events. Save each switch immediately and announce the result.
Use existing skeleton and retry patterns. The existing thumb transition provides
feedback under the global reduced-motion rule. No additional creative reference
is needed.

Used NOCTA's tracked Apple design language, Apple Design Skill and its mirrored
HIG guidance for toggles, layout and accessibility. Direct requests to Apple HIG,
Liquid Glass Gallery and MotionSites encountered proxy CONNECT 403.

## Implementation plan

Store one optional preference row per account. Missing rows and future Boolean
fields default on. Add self-scoped GET and PATCH at
`/api/v1/me/notification-preferences/`. Reject unknown fields and accept literal
JSON booleans. Return the complete effective object after successful writes.
Use a shared event-to-category mapping for inbox filters and both creation paths.
Filter publication followers in the existing query instead of reading each
recipient's preferences separately. Read preferences at the delivery decision:
the direct recipient lookup or the publication recipient query snapshot.
Updates committed before that decision apply. An overlapping event can use the
earlier snapshot. The action, activity and notification retain their existing
transaction boundary. Preference writes never modify existing inbox rows, and
there is no replay operation.

React scopes the query to the authenticated session and forwards cancellation.
The existing session boundary clears query state on account changes. Each
confirmed response replaces the cached values and serializes writes in the UI.

## Delivered contract

The migration `social.0005_notificationpreference` creates the optional
user-keyed row. GET returns `{"social": true, "music": true}` for an account
without a row and does not create one. PATCH accepts either or both fields,
requires at least one literal Boolean, and returns both effective values.
Field-specific writes preserve concurrent updates to separate categories.
Authentication, throttling, and cache headers follow the notification API.

## Local verification

Backend checks ran from the repository root with the local PostgreSQL
connection environment and `DJANGO_SETTINGS_MODULE=nocta.settings.test`.

```sh
.venv/bin/pytest --ds=nocta.settings.test -q tests/test_notifications_m8.py
.venv/bin/ruff check apps/social tests/test_notifications_m8.py
.venv/bin/ruff format --check apps/social/{models,preferences,notification_views,services,urls}.py apps/social/migrations/0005_notificationpreference.py tests/test_notifications_m8.py
.venv/bin/python manage.py check
.venv/bin/python manage.py makemigrations --check --dry-run
.venv/bin/python scripts/export_openapi.py --check
.venv/bin/python scripts/export_api_reference.py --check
git diff --check
```

The first backend run exposed an empty-body validation error, now fixed.
It also inherited development settings, under which the existing query-budget
test counted eight statements instead of five. A clean archive of M17
reproduced that result with the same settings. All 12 tests passed under
the repository's test settings with the pagination assertion intact.

Frontend checks ran from `frontend/`.

```sh
npm test -- src/features/notifications
npm run lint
npm run format:check
npm run contract:check
npm run build
CHROMIUM_EXECUTABLE_PATH=/usr/bin/chromium node --input-type=module -e "import {runIntegration} from './scripts/integration-backend.mjs'; await runIntegration({kind:'notifications',port:8018,config:'.m18-local.config.mjs'})"
```

Eleven frontend tests passed, including the existing Notification Center tests.
The temporary browser config selected `tests/real-notifications` with
`grep: /notification preferences persist/`, one worker, and Vite on 5198.
Three browser journeys passed at 375, 768 and 1440 pixels. Each covered
keyboard activation, focus, touch target size, overflow, axe, signed-out
visibility, a new signed-in session, a second account, and inbox history.
Contract validation verified 133 operations. The build passed with a
575.52 kB minified JS chunk warning. Physical-device, transactional-email,
full backend and unrelated milestone suites were outside these checks.
