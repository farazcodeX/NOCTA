# M7 — reference-driven website refinement

The existing M7 website now uses a shared, restrained material treatment, a compact
artist identity header, clearer music rows and a calmer player/Queue hierarchy.
The signature floating horizontal navigation, neutral palettes, restrained purple,
real data and single audio owner remain. No backend, API contract, route,
authentication, dependency or architecture change is part of this pass.

## What was learned and applied

The [source audit](M7_REFERENCE_IMPLEMENTATION_AUDIT.md) records every supplied
screenshot and each of the five ZIP images separately. The
[design language](../../docs/APPLE_DESIGN_LANGUAGE.md) was written before component
changes and cites the Apple skill and mirrored HIG text actually read.

| Source                                                                        | Concrete decision visible in the application                                                                                                                                                |
| ----------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Cosmos weather control and Alidoost music navigation                          | A raised, illuminated selected destination inside the existing floating capsule; labels return when desktop space permits. No additional blurred inner lens.                                |
| Tahoe blue player                                                             | Retain the artwork/identity, seek position and transport hierarchy; quieter secondary glyphs make the central play control distinct. Preserve NOCTA neutrals instead of copying blue glass. |
| SZA ocean player                                                              | Legible labels and grouped circular controls over a protected material fill. Keep real track artwork and the real waveform; do not add an ocean backdrop or decorative waveform.            |
| Green Send control                                                            | Narrow upper illumination and softer lower lip; distinguish filled, plain and outlined actions. Do not make every content button glass or change the palette to sage.                       |
| ZIP lens studies 1–5                                                          | Restrained edge light, contact shadow and perceived depth. No rainbow droplets, signatures, fabric backgrounds or refracted text in production.                                             |
| Apple materials, accessibility, layout, typography, motion and audio guidance | Glass only on functional layers; grounded content, meaningful hierarchy, readable text, existing semantics, short interruptible feedback and the existing M5 player.                        |

These are CSS approximations of material cues. They do not implement native Apple
refraction shaders. The earlier generated concepts are studies, not screenshots
of the website or evidence of inspecting Apple Music videos.

## Visible before/after changes

| Area                       | Before                                                                                           | After                                                                                                                                                                            | Implementation                          |
| -------------------------- | ------------------------------------------------------------------------------------------------ | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | --------------------------------------- |
| Material                   | Broad diagonal highlight; different shell/menu shadow recipes                                    | Shared vertical edge lighting, shaded lower lip, low-opacity contact/ambient shadow, protected 94%/96% fill, 20px backdrop blur                                                  | theme.css, reset.css, primitives.css    |
| Global navigation          | Icons hidden behind the same compact presentation even on wide screens                           | Existing capsule position/routes with readable desktop labels and raised selected lens                                                                                           | frame.css                               |
| Artist identity            | Large isolated circular avatar; biography/stats/follow consume most of the first mobile viewport | Rounded-square artist image next to identity on mobile; editorial desktop alignment; biography, counts and follow remain real and readable                                       | Profile.jsx, social.css                 |
| Music lists                | Track and actions split across lines even with desktop room                                      | Shared library/profile row layout puts controls inline when space permits; reserves play-control space for long names                                                            | library.css                             |
| Relationships and activity | Hover decorated the whole person row; activity metadata had little grouping                      | Person-name hover cue, aligned identity, grounded local selection and simple activity rail                                                                                       | social.css                              |
| Player and Queue           | Similar rings around secondary actions; Queue controls ran together                              | Plain secondary icons, distinct play control, grouped options/ranges, rounded bottom sheet using existing focus/dismissal component; one transport at the exact 768px breakpoint | Controls.jsx, frame.css, primitives.css |
| Appearance and fallbacks   | Inner appearance lens added another backdrop blur                                                | Lens uses surface light only; opaque/contrast/forced-color modes remove optical effects; unsupported CSS gets a solid base                                                       | frame.css, reset.css                    |

Artwork, content cards, biographies, rows, forms and activity remain grounded.
Empty/error/loading content uses the existing Notice components and shared type,
space and control tokens. No fake statistics, recommendations or decorative
content were added. The profile-specific capsule requirement takes precedence
over the broad brief's illustrative sidebar/mobile-tab suggestion.

## Actual website evidence

Screenshots are rendered from the existing React application against disposable
Django/PostgreSQL fixtures, with real authentication, follows, likes, playlists,
API requests and synthetic audio streams. No API response bodies are mocked by
the refinement capture suite. Screenshots use reduced motion for stable frames.
Fixture artwork is deliberately simple and includes a broken-image fallback.

The first baseline was captured before component edits. The final matching
baseline was regenerated from the exact original `f98f83e` application sources,
then the refined files were restored before after-captures. This allows both sets
to use the same confirmed follow state and capture harness. No Git history was
reset, rebased or merged. The test navigates within the router because credentials
are intentionally memory-only; a document reload ends that tab's session.

The evidence folder contains matching before/after captures at **375, 768 and
1440px**, in **dark and light**, each with **glass and opaque** variants. Scenes:
profile, followers, following, profile activity, following feed, Home, Discover,
Search, Track, Library, Playlist, Account, appearance settings, playing audio,
Queue, Create playlist, sign-in, registration, verification, password request and
password reset. Filenames are `{width}-{theme}-{scene}-{glass|opaque}.png`.

| Example                | Before                                                                          | After                                                                         |
| ---------------------- | ------------------------------------------------------------------------------- | ----------------------------------------------------------------------------- |
| Mobile light artist    | [Before](screenshots/m7-design-refinement/before/375-light-profile-glass.png)   | [After](screenshots/m7-design-refinement/after/375-light-profile-glass.png)   |
| Desktop dark artist    | [Before](screenshots/m7-design-refinement/before/1440-dark-profile-glass.png)   | [After](screenshots/m7-design-refinement/after/1440-dark-profile-glass.png)   |
| Tablet light followers | [Before](screenshots/m7-design-refinement/before/768-light-followers-glass.png) | [After](screenshots/m7-design-refinement/after/768-light-followers-glass.png) |
| Desktop dark activity  | [Before](screenshots/m7-design-refinement/before/1440-dark-activity-glass.png)  | [After](screenshots/m7-design-refinement/after/1440-dark-activity-glass.png)  |
| Mobile dark feed       | [Before](screenshots/m7-design-refinement/before/375-dark-feed-glass.png)       | [After](screenshots/m7-design-refinement/after/375-dark-feed-glass.png)       |
| Desktop light player   | [Before](screenshots/m7-design-refinement/before/1440-light-player-glass.png)   | [After](screenshots/m7-design-refinement/after/1440-light-player-glass.png)   |
| Mobile light Queue     | [Before](screenshots/m7-design-refinement/before/375-light-queue-glass.png)     | [After](screenshots/m7-design-refinement/after/375-light-queue-glass.png)     |
| Tablet dark appearance | [Before](screenshots/m7-design-refinement/before/768-dark-appearance-glass.png) | [After](screenshots/m7-design-refinement/after/768-dark-appearance-glass.png) |
| Mobile light opaque    | [Before](screenshots/m7-design-refinement/before/375-light-profile-opaque.png)  | [After](screenshots/m7-design-refinement/after/375-light-profile-opaque.png)  |

Earlier milestone screenshot folders are preserved. These are viewport captures,
not a claim to show every off-screen row, every data permutation or full-page
coverage at 200% text.

## Verification

All commands below completed successfully. Frontend commands run from `frontend/`
with `CHROMIUM_EXECUTABLE_PATH=/usr/bin/chromium` for Playwright runners.

| Command                                                                  | Final result                                                                                                   |
| ------------------------------------------------------------------------ | -------------------------------------------------------------------------------------------------------------- |
| `npm run check`                                                          | Source validation, ESLint, formatting, unchanged API contract, **88 unit tests**, production Vite build passed |
| `npm run test:e2e`                                                       | **48 passed**: existing 44 shell checks plus 4 new material/fallback checks                                    |
| `node scripts/test-social-backend.mjs`                                   | **9 passed**; rerun after the final tablet fix                                                                 |
| `node scripts/test-library-backend.mjs`                                  | **2 passed**                                                                                                   |
| `node scripts/test-playback-backend.mjs`                                 | **9 passed**; rerun after the final tablet fix                                                                 |
| `node scripts/test-track-backend.mjs`                                    | **13 passed**                                                                                                  |
| `node scripts/test-discovery-backend.mjs`                                | **10 passed**                                                                                                  |
| `node scripts/test-auth-backend.mjs`                                     | **5 passed**                                                                                                   |
| `NOCTA_REFINEMENT_PHASE=before node scripts/test-refinement-backend.mjs` | **6 passed**, original application sources, 252 screenshots                                                    |
| `NOCTA_REFINEMENT_PHASE=after node scripts/test-refinement-backend.mjs`  | **6 passed**, refined application sources, 252 screenshots; identical filename matrix                          |
| Selected backend pytest invocation below                                 | **217 passed**                                                                                                 |
| `git diff --check`                                                       | Passed                                                                                                         |

The six existing real suites total **48 tests**. They cover actual follows and
counts, relationship pagination/privacy, likes, playlist changes, continuous audio,
queue/seeking, navigation, auth/session boundaries, retries and accessibility.
The capture suite additionally plays real audio and audits Queue with axe at all
six width/theme combinations. No assertions were skipped or removed.

The four new browser checks test primary/secondary text at AA contrast over
black/white composited glass, prevent a nested lens filter, assert one tablet
Queue control, verify opaque/increased-contrast/forced-color styles, exercise
reduced motion and keyboard focus, and simulate the unsupported-CSS branch.
Existing browser coverage verifies OS reduced transparency independently of the
manual toggle, 44px navigation targets, 200% text, focus trapping/return,
Escape/outside dismissal and overflow across mobile/tablet/desktop widths.

During review, tests exposed the tablet boundary problem and the need to preserve
Queue access when removing duplicated mobile controls. Both were corrected and
the affected checks rerun. Capture synchronization was corrected to await real
collections and confirmed follow state; initial loading frames were replaced.

The selected backend run used the repository interpreter and test settings:

```sh
.venv/bin/python - <<'PY'
import os
from nocta.config import load_local_env
load_local_env('.env')
os.environ['DJANGO_SETTINGS_MODULE'] = 'nocta.settings.test'
import pytest
raise SystemExit(pytest.main([
    'tests/test_accounts.py', 'tests/test_auth_accounts.py',
    'tests/test_community.py', 'tests/test_social_milestone.py',
    'tests/test_m31_contract.py', 'tests/test_tracks_playlists.py', '-q',
]))
PY
```

This does not claim the full ingestion/release backend suite passed. No backend
files were changed. The full frontend check was completed against the final code;
subsequent report edits were checked for formatting separately.

## Limits and remaining recommendations

- Live Dynamo/Caffeina, Tahoe, Liquid Glass modal, official Materials and
  MotionSites links returned tunnel 403. The attached Tahoe screenshot and local
  mirrored HIG text were independently available and inspected.
- No accessible Apple Music Now Playing/Queue video was attached. No video review
  is claimed.
- Linux Chromium is available. Official Firefox and WebKit downloads both fail
  with HTTP 403 `Domain forbidden`; Safari, Firefox, physical iPhone, Android and
  non-Linux hardware were not verified. Device-sized Chromium viewports are not
  physical-device testing. Cross-engine parity remains a follow-up check.
- Unsupported-backdrop behavior is tested by selecting the application's actual
  CSS fallback branch in a controlled Chromium CSSOM simulation. This is distinct
  from executing in an old/unsupported browser engine.
- No new profiling trace establishes a specific FPS or GPU-memory improvement.
  The implementation removes one nested filter and animates no blur. No claim of
  universal performance or zero layout shift is made.
- Hosted CI is not established by local checks. No PR is created and nothing is
  merged. The existing feature branch is the delivery target.
