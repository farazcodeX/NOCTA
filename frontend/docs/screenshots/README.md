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
