# NOCTA global visual redesign

PR #18 subsequently merged this milestone at `377f4c0fa523c40bd4712a2d13cb0fd3c1ca8ab7`. The delivery/access limitations below are historical. See [post-redesign polish](POST_REDESIGN_POLISH.md) for the follow-up accessibility correction, cleanup and refreshed populated evidence.

## Scope and baseline

Starting main: `bcc7d67b20c2ad87a12c01a1b71c0d5d26818bf4`.
Branch: `feat/global-visual-design-redesign`.

The redesign applies to the real React application: Home; Discover, its taxonomy and filters; Search, results and pagination; sign-in; registration; verification/resend; password recovery; password reset; authenticated Account; Track Detail, artist metadata, repost controls and discussion; unavailable tracks; 404 recovery. Shared artwork cards, artist/playlist collections, rows, fields, buttons, skeletons, empty/error states, action menus, dialogs, drawers, sheets and the disabled player foundation inherit the new system. Development-only design review and component reference inherit it too. No backend, schema, API contract, authentication client, dependencies or lockfiles changed. No missing product features were added.

## Before and after

| Area       | Before                                                         | After                                                                                                        |
| ---------- | -------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------ |
| Identity   | Purple-tinted canvas, panels, gradients and prominent controls | Neutral charcoal or warm off-white; purple reserved for meaningful selected/status details                   |
| Navigation | Desktop rail, separate mobile bottom tabs, separate header     | One centered sticky glass capsule, icon links at compact widths                                              |
| Hierarchy  | Sidebar consumes content width; dense surfaces                 | Centered 82rem maximum shell, generous outer space, larger home typography, quieter content sections         |
| Materials  | Several independently colored glass treatments                 | Shared `.material` fill, edge, highlight, blur, saturation and shadow tokens                                 |
| Controls   | Purple primary actions                                         | Neutral high-contrast actions; tactile selected navigation, rounded inputs, existing circular player control |
| Appearance | Dark only                                                      | Light/Dark/System, saved UI preference, global opaque-material option                                        |

Dark foundations: canvas `#08090a`, panel `#111214`, raised neutrals `#18191c` / `#202124`, border `#2a2b2e`, text `#f5f5f3`, secondary `#aaa9a5`. Light: canvas `#f3f2ee`, panel `#f8f7f3`, raised neutrals `#ecebe6` / `#e6e5df`, border `#d2d1ca`, text `#191918`, secondary `#666660`. Secondary and muted text deliberately share an accessible tone rather than making small metadata difficult to read. Light purple uses `#6941b8` for contrast. Artwork keeps its own colors.

The system font stack, tighter display tracking, balanced headings, varied radii and spacing tokens preserve NOCTA's music identity without distributing hardcoded page colors. Native platform typography is used when available; no proprietary font is downloaded.

## Navigation and appearance architecture

`FloatingNavigation` replaces the rail and bottom tabs. Only actual routes are exposed: Home, Discover, Search and Sign in/Account. Unimplemented Library/Profile/Notifications destinations are not presented as functional links. The existing search route remains accessible directly from the capsule; the old separate search header is consolidated into that route. The settings button reveals a nonmodal panel with a native labeled appearance selector and Reduce Transparency checkbox. Escape returns focus to the trigger; pointer-outside and focus-out dismiss it. Route changes close the panel. Compact icon links keep their accessible names; every navigation action remains visible.

The capsule is a sticky element with reserved content space, safe-area insets, and a higher layer than the existing player. Compact controls retain 44px targets even when text is enlarged. Geometry assertions cover centering, content clearance and viewport overflow.

`public/appearance.js` runs before React and before paint. It reads only `nocta-appearance` and `nocta-opaque`; unavailable storage falls back safely. `Appearance` keeps the system media listener active even with the panel closed, cleans it up on unmount, and updates document theme and browser theme-color. Only UI preferences are persisted. Tokens remain exclusively in the existing in-memory authentication store; the real auth test asserts exactly the two permitted preference entries and empty session storage after reload.

## Reference inventory and adaptation

| Reference                                | Availability and characteristic                                | Adaptation                                                                                             | Excluded                                                   |
| ---------------------------------------- | -------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------ | ---------------------------------------------------------- |
| SoundCloud Discover screenshot           | Image absent from this chat; written description available     | Neutral dark music canvas, open horizontal layout, artwork-led collections                             | SoundCloud branding and exact layout                       |
| Liquid Glass Navigation screenshot       | Image absent; written capsule/reflection description available | Centered rounded capsule, fine illuminated edge, layered reflection, translucent regular material      | Claim of pixel comparison or identical reproduction        |
| Found on Cosmos screenshot               | Image absent; written tactile-control description available    | Raised active navigation capsule, softly highlighted control groups, existing circular player geometry | Original subject matter or unavailable functionality       |
| Other earlier Liquid Glass references    | Not present in this conversation                               | No visual comparison claimed                                                                           | Invented references                                        |
| `design/originals/Home.png`              | Inspected original desktop artwork and hierarchy               | Retain NOCTA brand, media geometry and collection identity; remove rail and dominant purple            | Fabricated live catalog or personalization                 |
| `design/originals/Mobile web – Home.png` | Inspected mobile spacing, artwork and player                   | Keep legible media and player identity; replace competing bottom navigation                            | Native-only interactions                                   |
| `design/originals/Track detail.png`      | Inspected track artwork, identity and discussion               | Preserve artwork/title hierarchy and discussion; neutralize surfaces                                   | Unimplemented playback/waveforms or related-track features |
| Remaining original PNG exports           | Preserved unchanged in `design/originals/`                     | Existing sample/source implementation remains available in development                                 | Claim that unimplemented native screens are web routes     |

Consulted the requested [Apple Design Skill](https://github.com/dickwu/apple-design-skill/blob/main/SKILL.md) and its `references/hig/` pages: accessibility, layout, typography, color, designing-for-macos, liquid-glass, materials, motion and popovers; also `references/cross-platform.md`. The source material was fetched as Markdown from the repository, without installing an unrelated runtime dependency.

Concrete guidance used:

- `layout.md`, Visual hierarchy: “Group related items to clearly express related information or functions.” Applied through section spacing, consolidated navigation and progressive appearance controls.
- `materials.md`, Liquid Glass: “Use Liquid Glass effects sparingly.” Functional layers receive glass; catalog content stays opaque. This is a CSS web adaptation, not native Apple's rendering.
- `typography.md`, Ensuring legibility: “In general, avoid light font weights.” Existing system typography uses regular, medium and semibold hierarchy.
- `accessibility.md`, Vision: enlarged-text and contrast guidance informed 200% checks and both-theme Axe audits.
- `motion.md`, Best practices: “Add motion purposefully, supporting the experience without overshadowing it.” Brief control/entrance feedback uses CSS opacity/transform and respects reduced motion; no animation library was added.
- `popovers.md`, Best practices: temporary appearance controls dismiss outside and retain changes; native web semantics and focus behavior are used.

[motionsites.ai](https://motionsites.ai/) returned HTTP 403. No claim is made to have reviewed its inaccessible patterns.

## Materials and accessibility

Regular glass uses a legible high-opacity neutral fill over a small blur area, a fine theme-specific edge, a restrained diagonal reflection and an inset highlight. Opaque `.material` is the default fallback without backdrop-filter support. Global Reduce Transparency, `prefers-reduced-transparency`, increased contrast and forced colors remove blur/transparent material; the existing track-specific opaque control still works. Reduced motion disables entrances, skeleton animation and control/theme transitions. Visible focus and the skip link remain intact. No scroll hijacking or perpetual animation is introduced.

## Evidence and reproduction

Screenshot directory: `docs/screenshots/global-redesign/` (paths relative to frontend).

- `home-{light,dark}-{375,393,768,1024,1440}.png`: full-page Home, including honest empty API states.
- `appearance-{light,dark}-{375,393,768,1024,1440}.png`: open settings and glass navigation.
- `{discover,search,auth-sign-in,auth-register,auth-verify,auth-forgot-password,auth-reset-password,account,track-unavailable,not-found}-{light,dark}-1440.png`: route/form evidence. Anonymous Account intentionally redirects to sign-in.
- `track-{light,dark}-{375,1440}.png`: actual Django/PostgreSQL fixture-backed artwork, identity and discussion.
- `account-authenticated-{light,dark}-1440.png`: authenticated account backed by the disposable integration database.

Shell screenshots use controlled empty API responses and are not presented as populated product data. Real track/account evidence uses existing isolated backend fixtures; no fixtures enter the production build. Screenshot capture is deterministic and runs from the existing browser tests. Original design exports remain unchanged.

Commands from `frontend/`:

```sh
npm run check
CHROMIUM_EXECUTABLE_PATH=/usr/bin/chromium npm run test:e2e
CHROMIUM_EXECUTABLE_PATH=/usr/bin/chromium node scripts/test-auth-backend.mjs
CHROMIUM_EXECUTABLE_PATH=/usr/bin/chromium node scripts/test-discovery-backend.mjs
CHROMIUM_EXECUTABLE_PATH=/usr/bin/chromium node scripts/test-track-backend.mjs
```

Build before browser tests. Integration runners require ports 5173 and 4173 free, PostgreSQL 17, the root `.venv` and private local `.env` configuration. They create and drop their own databases. To refresh committed evidence, run the shell and track suites; routine original M3/M4 screenshot capture flags are not needed.

## Delivery and limitations

Detailed final outcomes and commit links are recorded in the delivery message. GitHub API access returned Forbidden during setup of delivery; PR creation and hosted Actions results cannot be claimed unless an actual successful response is obtained. A compare link is not an opened PR. Browser coverage is Chromium in this cloud runtime, not a physical Apple-device review. The absent reference screenshots prevent exact reference comparison. The pre-existing Bubblewrap/AppArmor limitation affects audio/backend hardened testing, not these frontend/real-backend UI checks; this task does not weaken audio isolation.

## Verified local results

| Check                                                      | Final outcome                             |
| ---------------------------------------------------------- | ----------------------------------------- |
| Source validation, ESLint, Prettier and API contract drift | Passed; 126 existing operations unchanged |
| Vitest                                                     | 62 passed in 6 files                      |
| Production Vite build                                      | Passed                                    |
| Shell, responsive themes, keyboard, dialogs and appearance | 23 passed                                 |
| Real Django authentication browser suite                   | 5 passed                                  |
| Real Django discovery browser suite                        | 10 passed                                 |
| Real Django track/account browser suite                    | 13 passed                                 |
| Working tree whitespace check                              | Passed                                    |

The final browser total is 51 passing tests. Responsive theme checks cover 375, 393, 768, 1024 and 1440px; the existing shell additionally checks 1280px. Tablet navigation overflow at 200% text was corrected and the track suite rerun successfully. Axe audits in both themes and the existing responsive suites report no violations. Reduced motion, opaque materials, increased contrast, keyboard focus and system-following behavior are exercised. There are 46 committed redesign screenshots. Hosted GitHub Actions results are not represented by these local runs.

Implementation commit: `b0d89c517a2a87a5031c5a34dc209bf523faaa88`. The following verification/evidence commit is identified in the delivery message and branch history.

Verdict: **PARTIALLY COMPLETE** for the complete supplied brief: the global implementation and local verification are complete, but the unavailable external screenshot comparisons, inaccessible motionsites resource, GitHub API-dependent PR creation and hosted Actions inspection remain outstanding.

## Supplied reference follow-up

The user subsequently supplied the previously unavailable navigation, macOS Tahoe music-control and Found on Cosmos screenshots, plus two AVIF stills of the Light/Dark glass switch. These are visual references, not instructions to adopt the gallery's text or build its unrelated features. The initial inventory above records what was available during the first pass.

The switch stills show an oversized, almost circular clear lens projecting above and below a smaller pill. Light places the sun lens on the left; Dark places the moon lens on the right. The updated appearance control adapts this geometry with a fine rim, upper/lower reflections, an elevated lens and neutral caption. The original System/Light/Dark selector remains available, and activating the lens chooses an explicit Light/Dark preference. Cosmos informs the raised active control and edge lighting. The supplied navigation screenshot informs the fine reflective capsule edge. The Tahoe screenshot informs the transparent functional layer while NOCTA keeps its neutral canvas rather than copying the blue wallpaper or artwork.

The linked switch gallery returned HTTP 403. Static images do not establish the source motion: NOCTA's 420ms sliding lens, brief press deformation and lightly overshooting easing are an original interpretation. Reduced motion removes the transition and reduced transparency gives the lens an opaque fill. No animation dependency was added. The appearance switch has a stable accessible name, pressed state and native keyboard behavior. Updated appearance screenshots show the actual supplied-reference adaptation in both themes and all five widths.

Follow-up validation: 62 unit tests, all 24 shell/theme browser tests, source/lint/format/contract checks and the production build passed. The prior real-backend runs remain recorded above; they were not rerun for this appearance-control refinement. Both-theme shell screenshots were refreshed. The new lens's geometry uses a local control scale so its overhanging rim stays within the compact settings panel with enlarged document text.
