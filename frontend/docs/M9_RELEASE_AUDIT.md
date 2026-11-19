# M9 release audit

## Source and scope

Started from freshly fetched main `96f2102` (M8 merge PR #24, including overflow
correction `3b21338`). A final fetch still resolves main to `96f2102`. Work is on
`feat/frontend-m9-creator-studio`. Main was not merged, reset or rebased.

The change adds Studio, its tests/evidence/docs, two audited additive read APIs,
safe upload hints, the active-audio filter, generated contracts and an integration
job. There are no model migrations, new dependencies, new player/audio elements,
decoder bypasses or changes to the approved global navigation geometry.

## Verification performed in this environment

| Command / suite                                               | Result                                                                                                 |
| ------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------ |
| `npm run check` in frontend                                   | Source validation, ESLint, Prettier, generated contract, 106 unit/component tests and production build |
| `node scripts/test-auth-backend.mjs`                          | 5 passed                                                                                               |
| `node scripts/test-discovery-backend.mjs`                     | 10 passed                                                                                              |
| `node scripts/test-track-backend.mjs`                         | 13 passed                                                                                              |
| `node scripts/test-playback-backend.mjs`                      | 9 passed                                                                                               |
| `node scripts/test-library-backend.mjs`                       | 2 passed                                                                                               |
| `node scripts/test-social-backend.mjs`                        | 9 passed                                                                                               |
| `node scripts/test-notifications-backend.mjs`                 | 10 passed, including 375px light and enlarged-text checks                                              |
| `npm run test:e2e`                                            | 48 passed                                                                                              |
| `node scripts/test-creator-studio-backend.mjs`                | **11 passed** in the final complete run (5.6 minutes)                                                  |
| Full backend pytest in supported secured CI Docker image      | 461 passed, no skipped decoder tests                                                                   |
| `.venv/bin/python -m ruff check .`                            | Passed                                                                                                 |
| `.venv/bin/python -m ruff format --check .`                   | 171 files formatted                                                                                    |
| `.venv/bin/python manage.py check --database default`         | No issues                                                                                              |
| `.venv/bin/python manage.py makemigrations --check --dry-run` | No changes                                                                                             |
| `.venv/bin/python scripts/export_openapi.py --check`          | Strict generated schema matches                                                                        |
| `.venv/bin/python scripts/export_api_reference.py --check`    | Matches                                                                                                |
| `git diff --check`                                            | Passed                                                                                                 |

Existing backend integration totals are **58**, plus **48** browser-shell checks.
A targeted rerun also passed both boundary cases after correcting duplicate
fixture construction and checking first-upload failure feedback:

```sh
node scripts/test-creator-studio-backend.mjs --grep 'real (size|maximum)'
```

The 106 unit/component cases include new transport, validation, backoff,
restriction, duplicate-write and partial-artwork-save coverage. Unit transports
are explicitly simulated; real integration does not replace API response bodies.

The full backend command used the repository CI image and its existing confinement:

```sh
docker build --secret id=proxy_ca,src=/etc/ssl/certs/ca-certificates.crt \
  --target ci -t nocta-m9-worker:ci .
docker run --rm --read-only --tmpfs /tmp:mode=1777,size=512m \
  --tmpfs /app/var:uid=1000,gid=1000,mode=0700 --cap-drop ALL \
  --security-opt no-new-privileges:true \
  --security-opt seccomp=deploy/media-worker-seccomp.json \
  --memory 1g --cpus 2 --network container:nocta-db-1 --env-file .env \
  -e DJANGO_SETTINGS_MODULE=nocta.settings.test -e POSTGRES_HOST=127.0.0.1 \
  -e POSTGRES_PORT=5432 -e PYTHONPATH=/opt/test-deps \
  --mount type=bind,src=/workspace/NOCTA/.venv/lib/python3.12/site-packages,dst=/opt/test-deps,readonly \
  nocta-m9-worker:ci python -m pytest --ds=nocta.settings.test -q -p no:cacheprovider
```

`.env` stays private and ignored. The CA mount uses the existing supported build
secret; certificate/hash checks remain enabled. The native decoder preflight
fails this cloud host's read-only UID map. The supported container's unchanged
`python scripts/verify_decoder_runtime.py` passes isolated probe, rendition,
output probe and waveform checks. Local runs do not claim the named AppArmor
profile. Hosted CI explicitly loads/verifies `deploy/media-ci.apparmor` and passes
`NOCTA_APPARMOR_PROFILE=nocta-media-ci` to the creator runner.

## Visual and regression evidence

`frontend/docs/screenshots/m9/` contains 108 actual browser captures: 16 required
states at 375/768/1440 in both themes, plus overview/editor at 200% text in each.
The six visual scenarios pass horizontal-fit and critical/serious axe checks.
The final full creator run passed all 11 cases after the fixture, overflow and
first-failure feedback corrections.
Representative mobile/tablet/desktop, dark/light, artwork, confirmation, failed,
ready and enlarged-text images were visually inspected against M7/M8 foundations.

The editor's native audio file input initially overflowed at 375px/200% text.
Explicit width/min-width/max-width on Studio file controls fixes the actual
control. No overflow-hiding rule or global capsule change masks the issue.
Earlier captures and test reports were regenerated after the correction. Existing
M7/M8 screenshot files regenerated by regressions were restored to the approved
baseline; only M9 evidence is included.

## Runtime cleanup and publication

The creator runner uses an isolated database/media volume and removes its own
containers, including anonymous PostgreSQL data volumes. Generated reports,
dependencies, temporary audio, credentials and test databases are excluded from
Git/Docker build context. The JavaScript-only checks also exclude generated
creator reports, as they already exclude the existing browser reports.

The frontend CI matrix includes creator-studio and preserves its browser evidence.
Creator tests use a separate local frontend port/output directory so local
regressions can run independently. Existing integration lifecycle behavior is
retained for the other suites. The build succeeds with its advisory about a
JavaScript chunk slightly exceeding 500 kB; no new dependency was added.

Source commit `f22b6e573314b0c99e5d07f2d6502517b6d15998` was pushed to
`origin/feat/frontend-m9-creator-studio` and verified against `git ls-remote`.
The working tree was clean after that source commit. A documentation follow-up
records these publication results without changing tested application code.

PR creation with `gh pr create` returned GraphQL `Forbidden`. A direct REST
`POST /repos/farazcodeX/NOCTA/pulls` also returned `Forbidden`. Hosted inspection
with `gh run list` returned `Forbidden` for the branch's Actions runs. No PR was
created by these attempts; hosted CI remains unverified. No merge was attempted.
The frontend workflow includes the new secured creator job, but local success is
not a claim of hosted success.

Manual PR entry for the pushed branch:
<https://github.com/farazcodeX/NOCTA/pull/new/feat/frontend-m9-creator-studio>

## Hosted library CI follow-up

The reported PR #25 run `44268412017` failed when the owner-journey test read
`detail.can_edit_items`. The playlist creation callback waits for library cache
refreshes before navigating. A refreshed Library card exposes an `h3` with the
new playlist title during that interval. The test's unqualified heading selector
could match that card and capture `library` from the current URL as the playlist
ID, causing its later detail request to fail.

The test now obtains the UUID from the actual successful create response, waits
for that exact playlist URL, and requires the detail page's `h1`. It also asserts
that the expected detail read returned data before checking permissions. The
regression deterministically holds a real likes refetch while allowing the
playlist collection refetch to complete, confirms the intermediate card/Library
URL state, and then continues the real request. No API response body is mocked,
permission assertion removed, timeout increased, or retry added.

Validation: `CHROMIUM_EXECUTABLE_PATH=/usr/bin/chromium node
frontend/scripts/test-library-backend.mjs` passed **2/2 in each of three
consecutive runs**, each with a fresh isolated database (six passing executions).
ESLint, formatting and diff checks passed. Generated M6 screenshots were restored
to the approved baseline. Hosted logs remain inaccessible through the GitHub API
(`Forbidden`); these local results do not establish hosted CI success.

## Hosted notifications CI follow-up — 2026-11-19

Reported PR #25 run `44281615697` timed out waiting to click `Try again` in
`real transport errors and loading recovery preserve unread state`. The test
removed its network-failure route before clicking. A focus-triggered refetch or
unread-count refresh can then recover the notification list automatically,
removing the error and retry button. A separate real-backend reproduction
confirmed that a focus refresh after restoring transport removes the button
without a click.

The recovery test now keeps its simulated outage active through automatic
refetches and restores real transport only when the actual retry button receives
the click, before React starts refetching. It deliberately triggers a background
focus refresh between the error screenshot and retry and verifies that the
outage still holds. After the click it waits for a successful real list response
and the rendered notification list. A real comment creates an unread notification;
the test compares unread IDs and counts before/after recovery, then removes only
that fixture notification. Route cleanup waits for active handlers.

No application behavior, API response bodies, timeout or retry policy changed.
The targeted recovery case passes, including background-refetch and unread-state
assertions. Generated M8 screenshots are restored to the approved baseline rather
than included as unrelated changes. Hosted run inspection still returns GitHub
API `Forbidden`; local results do not establish hosted CI success.

Final validation: `CHROMIUM_EXECUTABLE_PATH=/usr/bin/chromium node
frontend/scripts/test-notifications-backend.mjs` passed **10/10 twice** in
consecutive fresh-database runs (**20/20 executions**, 2.1 and 2.3 minutes).
The formerly timing-out recovery case passed in 2.8 seconds in each full run.
Targeted ESLint, Prettier and diff checks also passed. Application code and the
remaining integration suites were unchanged by this test-only correction.

## Hosted discovery CI follow-up — 2026-11-19

Reported PR #25 run `44533821985` failed the public search/history journey while
waiting for `No results yet`. Search parameter updates used React Router's
normal deferred rendering. Rapid category changes and subsequent form edits
could therefore read an older category/query snapshot and overwrite the intended
search before its empty-result request reached the correct state.

The original journey reproduced a related lost-category failure in all three
runs with sixfold browser CPU throttling: selecting Artists and editing the
query could leave Tracks selected. Opting Search's parameter updates into the
existing `flushSync` navigation option made that same unmodified journey pass
all three throttled runs. Search URL/form state now commits before the next edit
uses it. The 300 ms debounce, API queries and history semantics are retained.

The original journey's assertions remain unchanged. A new real-backend regression
uses CPU throttling to cover rapid category changes, explicit submission,
debounced typing, actual empty results, clearing, and Back/Forward restoration.
It resets the browser throttle afterward. No timeout increase, retry or new
dependency was added; no backend or API contract changed.

The full frontend `npm run check` passes source validation, ESLint, Prettier,
contract validation, all 106 unit/component tests and the production build.
Hosted logs remain inaccessible through the GitHub API (`Forbidden`); local
passes do not establish hosted CI success. Generated screenshots are restored
to the approved baseline, and temporary reproduction files are not committed.

Final validation: `CHROMIUM_EXECUTABLE_PATH=/usr/bin/chromium node
frontend/scripts/test-discovery-backend.mjs` passed **11/11 twice** in consecutive
fresh-database runs (**22/22 executions**). Discovery now includes the new pressure
regression in addition to its original 10 cases. `node
frontend/scripts/test-playback-backend.mjs` with the same Chrome selection passed
**9/9**, covering persistent playback, route navigation and queue behavior.
The pre/post-fix pressure experiment failed three times before the change and
passed three times afterward. No unrelated screenshot changes are committed.
