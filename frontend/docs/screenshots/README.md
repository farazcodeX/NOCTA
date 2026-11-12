# Screenshot provenance

`live-393.png` and `live-1440.png` are actual populated M3 Home renders from the
M3.1 branch. They use a real Django server, actual serializers/media views and a
uniquely named disposable PostgreSQL database. No empty API fixture or response
forwarding interceptor is used for these captures.

The deterministic catalog includes real test artist records, nullable metadata and
stored artwork/avatar files. Images are rasterizations of the existing approved
`src/assets/violet-disc.svg`, `rose-orbit.svg` and `blue-blocks.svg`; they are not
stock photos or newly invented artwork. Other integration fixtures exercise absent
credits/images and broken image references. These records exist only in the test
DB and do not represent a production catalog or tested audio stream.

From `frontend/`, after installing locked frontend/backend dependencies and starting
local PostgreSQL with a create/drop-capable test role:

```sh
NOCTA_CAPTURE_SCREENSHOTS=1 CHROMIUM_EXECUTABLE_PATH=/usr/bin/chromium node scripts/test-discovery-backend.mjs
```

The test checks populated data, absence of loading/error surfaces and successful
image loads before capture. Viewports are 393×852 and 1440×1114; full-page PNG heights
follow the rendered content. The committed captures measure **393×2814** and
**1440×2881** pixels. The runner cleans up its server, database and temporary
mail/media. Normal runs write image evidence into Playwright test results; only the
explicit capture flag updates these two committed files.

The other `live-*`, `approved-*` and `live-enlarged.png` images are historical M1
foundation evidence, not current M3 catalog captures. Routine shell tests now write
their empty-state/reference screenshots into test results rather than overwriting
committed evidence. Original exports and `design/SPECIFICATION.md` remain untouched.
Separate design-alignment work was not present in the starting main tree; these
captures show the current implementation, not a proposed redesign.

## M4 track detail evidence

`m4-*.png` are API-backed captures from the isolated M4 Django/PostgreSQL runner,
using stored PNGs rasterized from the approved `blue-blocks.svg`/`rose-orbit.svg`.
Fixture titles, artists, comments and social counts are real test database records;
none of them are production defaults. Counts can reflect earlier writes in this
serial suite. Each PNG is a viewport capture, not a stitched full-page mockup.

| Files                                                      | Viewport           | Evidence                                                                             |
| ---------------------------------------------------------- | ------------------ | ------------------------------------------------------------------------------------ |
| `m4-detail-1440.png`, `m4-detail-393.png`                  | 1440×900 / 393×900 | Artwork/identity and responsive composition                                          |
| `m4-comments-1440.png`, `m4-comments-393.png`              | 1440×900 / 393×900 | Actual authors, bodies and informational timestamp chips                             |
| `m4-comment-entry-1440.png`, `m4-comment-entry-393.png`    | 1440×900 / 393×900 | Authenticated flow-based composer and focus/draft                                    |
| `m4-repost-active-1440.png`, `m4-repost-inactive-1440.png` | 1440×900           | Backend-confirmed pressed/unpressed repost and counts                                |
| `m4-loading-1440.png`                                      | 1440×900           | Artwork/text skeletons while an actual response is delayed, then continued unchanged |
| `m4-unavailable-1440.png`                                  | 1440×900           | Generic unavailable state that discloses no hidden track metadata                    |

```sh
# frontend/, with local disposable PostgreSQL ready
NOCTA_CAPTURE_SCREENSHOTS=1 CHROMIUM_EXECUTABLE_PATH=/usr/bin/chromium node scripts/test-track-backend.mjs
```

No physical iPhone, Safari or system keyboard capture is implied by Chromium
viewport screenshots. Normal runs write evidence into Playwright test results;
only the explicit capture flag changes committed images. Original design exports
and the earlier M3 evidence are preserved.
