# M7 screenshot provenance

Actual React app served by Vite, with Django/PostgreSQL disposable social fixture
DB, temporary media, genuine social service events and synthetic test audio. No
production user data, external image models or mock API response forwarding.

From frontend, with ports 5173/4173/8007 free:

```sh
npm run build
NOCTA_CAPTURE_M7=1 CHROMIUM_EXECUTABLE_PATH=/usr/bin/chromium node scripts/test-social-backend.mjs
```

Capture is opt-in so ordinary social CI tests do not overwrite these references.
The runner creates/drops its unique database and stops owned services. Intercepted
requests in the failure test are aborted or delayed then continued to real Django;
no fabricated response bodies are substituted.

Inventory: profile-dark-tracks; followers; following-state; following-feed;
empty-profile; profile-loading; profile-{375,768,1440}-{dark,light};
profile-activity-{375,768,1440}-{dark,light}. All files are PNGs.
Full-page screenshots include the fixed M5 dock at the viewport boundary. They are
not physical-device evidence. The portrait/tablet/desktop widths are Chromium
viewports; both theme and 200% text checks run in the social browser suite.
