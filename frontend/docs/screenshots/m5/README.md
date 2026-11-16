# M5 comparison captures

24 before/after pairs cover Home, Discover, Search, Track, authenticated Account
and open navigation/settings at 375/1440 × dark/light. Viewports are 960 px tall.

The before source is main commit `45627650c574d9cc879a8f82368deb5d31bef3a7`,
extracted outside the checkout with `git archive`. Both servers use the same real
Django/PostgreSQL disposable playback fixture (`scripts/frontend_integration.py`,
kind `playback`), including synthetic MP3 delivery and approved SVG artwork.
There are no production users or credentials in the captures. The full-page
screenshots rewritten by older suites are intentionally excluded from this change.

With original/modified servers already running against that fixture, from frontend:

```sh
NOCTA_BEFORE_ORIGIN=http://127.0.0.1:5183 \
NOCTA_AFTER_ORIGIN=http://127.0.0.1:5184 \
CHROMIUM_EXECUTABLE_PATH=/usr/bin/chromium node scripts/capture-playback.mjs
```

`comparison.json` lists raw pixel-difference bounding rectangles; these are
observations, not equality assertions. Feature areas change intentionally.
See the M5 report for the scope and limits of the design-freeze review.
