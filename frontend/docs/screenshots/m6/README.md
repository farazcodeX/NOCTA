# M6 screenshot provenance

Captured by `tests/real-library/library.spec.js` against the disposable real
Django/PostgreSQL library fixture runner. No production records or credentials.
Run from frontend with ports 5173/4173/8006 free:

```sh
npm run build
CHROMIUM_EXECUTABLE_PATH=/usr/bin/chromium node scripts/test-library-backend.mjs
```

Images are written here only by that explicit journey. Generic browser regression
suites may overwrite older screenshot directories; preserve unrelated changes and
restore only their generated changes after validation. Theme captures set the
existing data-theme attribute; mobile width is 375px. Full-page PNGs can include
content below the viewport, including dialog backdrops ending at the viewport.
