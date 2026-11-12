# M4 — Track detail

## Product and API decisions

`/track/:trackId` is the canonical route. Home/discovery track cards and rows, and
track search results, link to it. Artist and playlist cards keep their own behavior.
Navigation carries only the prior catalog URL. New track navigations start at the
identity header; history POP does not force a scroll reset. Refresh/deep links work
with the existing Vite history fallback. Production hosts must also serve `index.html` for
client routes, as for existing routes.

The feature uses generated operations through the existing authenticated client:

| Operation                                        | Request                                         | Behavior                                                                                                 |
| ------------------------------------------------ | ----------------------------------------------- | -------------------------------------------------------------------------------------------------------- |
| `tracks_retrieve`                                | GET track UUID                                  | Actual artist details, artwork, description, genre/tags, duration, status, visibility and social summary |
| `tracks_comments_list`                           | GET with `page`, `page_size=10`, `ordering`     | Newest, oldest or millisecond timestamp ordering; safe same-origin/path pagination and deduplication     |
| `tracks_comments_create`                         | POST `{body, timestamp_ms}`                     | Trimmed 1–2,000 characters, optional integer milliseconds; no playback-derived positions                 |
| `tracks_repost_update` / `tracks_repost_destroy` | PUT / DELETE, no body                           | Server-confirmed repost state/count; no fabricated repost-author list                                    |
| `tracks_artwork_retrieve`                        | GET, existing bearer transport, raster response | Private artwork uses memory-only object URLs, revoked on unmount; tokens never enter image URLs          |

The timestamp input accepts `m:ss` with up to three fractional digits. Empty becomes
`null`. The frontend sends only `timestamp_ms`; Django supplies seconds and rejects
inconsistent units, negative offsets and offsets beyond the track. Timestamp chips
are text, without seeking actions. Dates use the viewer's browser locale/time zone.

The backend exposes owner-private detail reads and comment reads, but social creation
uses its public-track policy. Owner-private controls are read-only. Anonymous writes
require sign-in. Missing, private-to-visitor and deleted IDs share an unavailable
screen without title, owner, artists or artwork. Malformed UUIDs make no API request.
Explicitly returned taken-down metadata can be marked unavailable; writes are disabled.

Detail/comment/artwork queries have separate track, viewer-scope and ordering keys,
consume AbortSignals, and never retain another track as placeholder data. Viewer
scope changes at authentication boundaries, not token rotation; existing memory-only
tokens and cache clearing remain. A late 401 cannot replay an old account's write as
a newly signed-in account. Retrieval errors replace stale detail content. Mutation
callbacks ignore an obsolete viewer scope. Comments/reposts invalidate detail,
comments and discovery data. Counts always come from the backend, whose privacy
filters mean an optimistic `+1` could be wrong.

Mutations are locked while pending; comment drafts and their idempotency key survive
an uncertain transport failure. Explicit retry repeats the same request key for an
unchanged draft. Repost PUT/DELETE are idempotent. Network mode deliberately attempts
requests when offline so the page can show actionable failures, rather than leaving
an unexplained paused submission. Rate-limit feedback respects Retry-After.

No production backend/model/schema changes, dependencies, playback endpoints,
audio elements, waveform, seek controls, likes, queue or artist profiles were added.
The old shell playback placeholder is hidden on this route. Test-only fixture seeding
extends the existing disposable PostgreSQL runner; it does not populate production.

## Design reference inventory

The original exports are unchanged. The desktop uses the original artwork-left,
identity-right hierarchy; description and discussion replace the excluded waveform
area. Mobile stacks artwork/identity, makes the composer flow with the document and
keeps bottom safe-area clearance. Glass is reserved for functional action/composer
surfaces; titles, descriptions, artwork and comment text remain stable.

| Reviewed input                                                       | Pattern and behavior                                                                    | Applied decision                                                                                      | Intentionally omitted                                                                          |
| -------------------------------------------------------------------- | --------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------- |
| `Track detail.png`                                                   | Large cover beside title, small metadata, discussion below                              | Desktop grid, artist identity, editorial title, restrained separators and comments                    | Player, waveform, likes, unverified related content                                            |
| `Foundations.png`                                                    | Near-black/purple tokens, type hierarchy, control scale                                 | Existing variables, system font, 44 CSS px control minimum, opaque music content                      | A second palette/type system                                                                   |
| `iPhone – Home.png` and `Mobile web – Home.png`                      | Large image-led content, compact floating navigation                                    | Mobile artwork scale, stacked identity, existing mobile tabs and safe-area spacing                    | Unavailable feed content                                                                       |
| `iPhone – Now Playing.png`                                           | Artwork-led hierarchy, legible identity, spacious separation                            | Cover proportions and narrow-screen title/artist grouping                                             | Now Playing UI and transport controls                                                          |
| `iPhone – Queue sheet.png`                                           | Rounded elevated controls, purple selected treatment, tidy rows                         | Repost selected state, rounded composer, comment row rhythm                                           | Queue, swipe actions and sheet without a real need                                             |
| `iPhone – Search.png`                                                | Narrow-screen search/category hierarchy and compact rows                                | Track-result links retain search context; metadata wraps deliberately                                 | New search architecture                                                                        |
| User screenshot: Found on Cosmos weather selector                    | White frosted rounded rail, raised selected circle, delicate edge and soft shadow       | Real Reduce Transparency toggle with round thumb, restrained highlight and ample space                | Weather icons and white theme                                                                  |
| User screenshot: macOS Tahoe 26 music panel                          | Blue-white translucent slab, rounded artwork, fine prismatic rim and white text         | Solid artwork plus lavender edge-lit action/composer material; readable high-opacity fill             | Playback controls and blue desktop wallpaper                                                   |
| User video: `20261112-1542-40.9135485.mp4`, reviewed frames at 3s/7s | Dynamo Caffeina lens slab, curved refraction/dispersion, moving material over real text | Layered fill, directional edge/reflection, inner highlight, shallow shadow and small pressed movement | WebGL lens distortion, continuous tumbling or expensive sampling on content                    |
| User prompt: minimalist toggle, soft whites/greys, 16:9              | Frosted monochrome control, gentle light, negative space                                | Small functional transparency preference, soft grey thumb, rounded edges                              | Harsh shadow, saturated toggle, text-heavy control                                             |
| User blue/white mobile prompt, 9:16 (provided twice)                 | Calm rounded panels, soft gradient light, orderly layout                                | Mobile spacing and quiet bounded material highlights adapted to NOCTA purple                          | Recoloring the whole platform blue/white                                                       |
| User modal prompt, 16:9                                              | Dark background, frosted/glossy layers, subtle depth, restrained accent                 | Composer focus surface and high-contrast inset input with lavender edge                               | A decorative modal; no modal screenshot was supplied, so only the written prompt was inspected |
| User dark/vibrant mobile prompt, 16:9                                | Glossy ambient material, layered depth, gradient accents                                | Controlled purple-tinted action surface and repost state with a clear border                          | Oversaturation, busy backgrounds, heavy texture and unbalanced typography                      |

All supplied negative prompts informed the same constraints: readable contrast,
soft shadows, no harsh lighting, clutter, excessive detail, sharp edges or watermarks.
Aspect ratios/style parameters describe the references, not production browser dimensions.

### External access and Apple guidance

On this task, direct HTTPS attempts to each of these returned
`curl: (56) CONNECT tunnel failed, response 403` / `HTTP/1.1 403 Forbidden`:

- https://liquidglassdesign.com/
- https://liquidglassdesign.com/gallery/liquid-glass-component-dynamo-caffeina
- https://liquidglassdesign.com/gallery/liquid-glass-macos-tahoe-26
- https://liquidglassdesign.com/gallery/liquid-glass-ui-modal-window
- https://motionsites.ai/

No observations are attributed to inaccessible live sites. The supplied screenshots,
written prompts and video are the actual inspected substitute material. MotionSites
could not be inspected; the small entrance and pressed feedback are implementation
judgments, not copied site behavior.

The Apple Design Skill was read from the local clone of
https://github.com/dickwu/apple-design-skill (`SKILL.md` and relevant accessibility,
layout, typography, color, iOS design, tab bars, sheets, entering data, materials,
Liquid Glass and motion references). `accessibility.md` › Mobility gives the
44×44 iOS target guidance; Vision calls for contrast testing; Speech calls for
keyboard-only navigation. `liquid-glass.md` › Accessibility describes opaque fills
for reduced transparency and reduced motion without morphing/refraction. These
principles are translated to mobile web, without claiming native material parity.

The page's Reduce Transparency preference also makes its shell material opaque.
No-backdrop-filter browsers start with a solid fill. Reduced transparency, higher
contrast and forced-colors media get solid surfaces/no reflection; reduced motion
disables entrance/hover transitions through the existing global rule. Content width
queries accommodate text enlargement beside the desktop rail. The composer is in
normal flow, its controls use 16px minimum text, and VisualViewport keyboard shrink
hides mobile tabs while editing. Physical iPhone/Safari behavior is not asserted.

## Validation and evidence

From `frontend/`, with local disposable-DB credentials and locked dependencies:

```sh
npm run check
CHROMIUM_EXECUTABLE_PATH=/usr/bin/chromium npm run test:e2e
CHROMIUM_EXECUTABLE_PATH=/usr/bin/chromium node scripts/test-auth-backend.mjs
CHROMIUM_EXECUTABLE_PATH=/usr/bin/chromium node scripts/test-discovery-backend.mjs
CHROMIUM_EXECUTABLE_PATH=/usr/bin/chromium node scripts/test-track-backend.mjs
```

Real M4 tests cover route/history/refresh, public/authenticated/private/deleted reads,
artist/artwork success and missing/broken fallbacks, pagination/order/timestamps,
creation/idempotency/rejections, anonymous writes, repost on/off/summary, transport
failures/retry, keyboard focus, reduced motion/transparency, axe, text enlargement
and overflow at 375/393/768/1024/1440. Fault tests abort transport or delay and then
continue the unchanged real response; they never replace an API response body.

The mandatory GitHub Actions matrix includes `track` alongside `auth` and `discovery`.
Workflow configuration and local results are not evidence of a successful hosted run.
See the chat delivery report for verified counts, commit IDs and hosted status.
