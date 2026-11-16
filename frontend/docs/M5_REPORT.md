# M5 audio playback and queue

## A. Summary and status

M5 implementation is complete for the existing browser/API workflow. Production
release validation is not complete: hosted CI, Safari/Firefox, physical iPhone and
screen-reader testing were not performed. M6–M11 were not started.

## B. Baseline

Started from clean `origin/main` at `45627650c574d9cc879a8f82368deb5d31bef3a7`
on `feat/frontend-m5-playback`. No dependencies, lockfiles, backend application
code, schema or tokens changed. The Python integration fixture harness now has a
playback fixture; it creates synthetic media in a disposable PostgreSQL database
and temporary media directory, following the existing integration lifecycle.

## C. API mapping

See [M5_API_MAPPING.md](M5_API_MAPPING.md). All requests use committed operation
names. Public streams work anonymously. Authorized playback uses session-bound
short-lived tickets. The media-source URL exception to the brief's blanket URL
prohibition follows the existing backend contract; credentials never enter browser
navigation or persisted preferences.

## D. What was built

One application-scoped audio owner; abort and session guards; public/private media;
Range delivery; short-lived ticket renewal; buffering, unavailable and retry states;
play/pause, seeking, volume/mute, previous/next, client repeat/shuffle; queue add,
play-next, remove, reorder and clear; waveform and comment timestamp seeking;
track/card/row/search play controls; Media Session metadata and actions where
supported. Track IDs and volume are the only persisted preferences. Logout unloads
the source, stops playback and clears the queue. The transport appears on Track
once playback starts; the idle Track layout retains its existing shell.

## E. Design-freeze evidence

The original frontend was extracted with `git archive origin/main frontend` into
an external comparison directory, with shared installed dependencies (no additional
Git checkout or worktree). Original and modified Vite servers used the same
isolated API fixture on port 8005. `scripts/capture-playback.mjs` captured Home,
Discover, Search, Track, authenticated Account and the open navigation/settings
surface in both themes at 375 and 1440 px: 24 pairs, 48 screenshots. Screenshots
are viewport captures at 960 px height, not exhaustive full-page pixel proofs.

Tokens, type, themes, original shells and navigation styles were preserved. New
controls use existing buttons, dialogs and materials. Comparisons show changes in
feature regions (play overlays, transport, track actions and seekable timestamps).
`comparison.json` records raw difference bounds; it does not assert pixel equality.
Small image-rasterization/timing differences are possible. Mobile track actions wrap
when the new buttons require space. New playback UI is the explicit design-freeze
exception; physical devices remain unverified.

## F. Tests

Commands run from `frontend/` with system Chromium:

| Command                                                                              | Result                                                                                                                                                                        |
| ------------------------------------------------------------------------------------ | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `npm run check`                                                                      | Passed: source validation, lint, formatting, 126-operation contract check, 70 unit/component tests and production build.                                                      |
| `CHROMIUM_EXECUTABLE_PATH=/usr/bin/chromium node scripts/test-playback-backend.mjs`  | 9 passed: real Range delivery, waveform and comment seeking, session tickets and renewal, private owner access, logout, queue edits, offline retry and five-width axe checks. |
| `CHROMIUM_EXECUTABLE_PATH=/usr/bin/chromium npm run test:e2e`                        | 44 passed.                                                                                                                                                                    |
| `CHROMIUM_EXECUTABLE_PATH=/usr/bin/chromium node scripts/test-auth-backend.mjs`      | 5 passed.                                                                                                                                                                     |
| `CHROMIUM_EXECUTABLE_PATH=/usr/bin/chromium node scripts/test-discovery-backend.mjs` | 10 passed.                                                                                                                                                                    |

Also from `frontend/`, `CHROMIUM_EXECUTABLE_PATH=/usr/bin/chromium node scripts/test-track-backend.mjs` passed all 13 tests.

From the repository root: `uv run --frozen ruff check scripts/frontend_integration.py`
and `uv run --frozen ruff format --check scripts/frontend_integration.py` passed.
Axe checks reported zero violations on the tested playback surfaces. Old assertions
that forbade play controls and required noninteractive timestamp spans now verify
the M5 controls. The track suite's no-autoplay monitor is restricted to API paths;
Vite's playback JavaScript modules are not media requests. No assertions were
removed or disabled. Initial failures were diagnosed and corrected before handoff.

Hosted CI, real devices, Safari/Firefox, screen readers, background tab suspension,
and long-duration listening across production rate limits were not verified.

## G. Screenshots

See [screenshots/m5/before](screenshots/m5/before) and
[screenshots/m5/after](screenshots/m5/after). All catalog imagery and metadata in
these captures come from real Django responses with deterministic synthetic fixtures;
they are not production user records. `capture-playback.mjs` requires two already
running frontend servers via `NOCTA_BEFORE_ORIGIN` and `NOCTA_AFTER_ORIGIN`.

## H. Git and CI

Frontend CI includes a required `playback` integration matrix entry. The initial
hosted playback job failed before executing tests because FFmpeg was absent on
Ubuntu's runner. The playback matrix job now explicitly installs FFmpeg with APT
and verifies the executable before starting the fixture server. This fixes the
missing CI prerequisite; hosted success still requires a new Actions run. Local results
do not establish hosted CI success. Branch and PR status are reported in the final
handoff; no merge or production deployment is performed.

## I. Remaining work and limitations

The backend's default 60-second tickets and 30/hour ticket-issuance throttle can
limit long continuous authenticated listening and rapid track changes. The player
fails closed and permits explicit retry; server policy changes need a separate
backend decision. Renewal reloads the audio source and may produce a small audible
gap; this is not a gapless player. Optional waveform failures leave normal seeking
available. External devices, real network-loss patterns and browser background
suspension deserve release testing. No likes, upload, playlist editing, external
catalog integrations or qualified playback analytics were added by M5.
