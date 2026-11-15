# Post-redesign polish and accessibility

## Baseline and scope

Starting main: `377f4c0fa523c40bd4712a2d13cb0fd3c1ca8ab7` (PR #18). Fetched before work; its three implementation commits `b0d89c5`, `531f278` and `f1d56de` are present. The working tree started clean. Branch: `fix/post-redesign-polish-accessibility`.

The external `/workspace/NOCTA_REDESIGN_AUDIT.md` was inspected as a local audit artifact, not assumed to be committed. The previous milestone's 24-test audit run passed on the identical baseline tree. This milestone adds more specific checks that exposed enlarged-player overflow that those page-level checks missed.

This milestone keeps the established palette, artwork, floating top navigation, oversized appearance lens, typography, route behavior and frontend architecture. No backend source, API, models, migrations, authentication storage, dependency declarations or lockfiles changed. No new libraries were added. Security isolation and the audio runtime are untouched.

## Accessibility remediation

The old `prefers-contrast: more` rule used `:root` (specificity 0,1,0), while Light's tokens used `:root[data-theme='light']` (0,2,0). Later source order could not overcome the stronger Light selector. Consequently Light secondary text and borders stayed at normal values.

The preference overrides now live after both palettes in `src/design-system/theme.css`, using `:root, :root[data-theme]`, followed by the equally specific Light border override. This fixes both explicit Light and System-resolved Light. No specificity escalation through `!important` was needed. Secondary text and muted metadata resolve to primary ink in increased contrast; neutral borders, material edges and focus colors strengthen. Selected navigation/taxonomy/tab outlines clarify state, while `:not(:focus-visible)` ensures the selected outline cannot suppress the stronger keyboard-focus outline.

A separate `--control-border` distinguishes functional boundaries from decorative dividers. Form fields, search fields, appearance selector/lens, neutral outline buttons, discussion sorting and comment inputs now use it. Decorative card/section dividers keep their quiet normal token. Increased contrast uses solid glass fallbacks, readable status labels and clear functional boundaries without replacing the overall neutral design.

### Measured contrast

Ratios use the WCAG sRGB relative-luminance formula, from actual token colors. The browser test also reads rendered computed colors for representative controls; it does not estimate screenshot pixels. `tests/browser/polish.spec.js` attaches its computed measurements and ratios to the Playwright report.

| Mode            | Secondary / canvas | Muted / soft surface | Functional border / soft surface |
| --------------- | -----------------: | -------------------: | -------------------------------: |
| Light normal    |             5.16:1 |               4.84:1 |                           3.29:1 |
| Light increased |            15.71:1 |              14.74:1 |                           4.06:1 |
| Dark normal     |             8.47:1 |               7.47:1 |                           3.91:1 |
| Dark increased  |            18.26:1 |              16.10:1 |                           5.30:1 |

Normal text meets 4.5:1; this also exceeds the 3:1 large-text requirement. Representative functional boundaries exceed 3:1. Primary text/canvas is 15.71:1 in Light and 18.26:1 in Dark. Before remediation, Light's increased secondary/canvas remained 5.16:1; it is now 15.71:1. The old shared field border/soft-surface ratio was 1.28:1 Light and 1.24:1 Dark; the separate control token corrects that without strengthening every normal divider. Dark increased secondary already used primary ink previously; the new rule also correctly strengthens muted metadata and neutral boundaries.

These are opaque token/control measurements, not a claim that every possible translucent background has been exhaustively measured. Axe additionally audits actual rendered pages, including the appearance panel and real-backend Track/Account increased-contrast states.

### Keyboard, preferences and responsive defects

The native lens button, native System/Light/Dark selector and checkbox retain their interaction model and persistence. The broader real-account audit found a WCAG 2.5.3 label-in-name defect: the visible Light caption was absent from the old “Dark appearance” accessible name. The stable name is now “Light / Dark appearance”, with a description explaining that pressed selects Dark and unpressed selects Light. The shell/discovery Axe tag sets now explicitly include WCAG 2.1 A, so this rule is covered rather than omitted. This also exposed track-card/row link labels that omitted visible genre and duration metadata. The link name now explicitly combines the same visible title, metadata and optional row number; two unit regressions cover cards and rows. An explicit name is retained because Chromium did not reliably derive a link name through the nested article structure during the real-navigation test. Explicit whitespace between row number, title and subtitle also keeps DOM word boundaries consistent with the full label; without it, the audit concatenated adjacent block text. Links, routes and API behavior are unchanged. Navigation links retain accessible names. Native dialog focus trapping/restoration and menu Arrow/Home/End/Escape behavior are verified with existing components rather than replaced with a new architecture. Increased-contrast menu/status/modal audits run in both themes. The logo link now has the same 44px minimum target intention as other navigation actions.

Tests cover operating-system increased contrast, forced colors, manual opaque materials, OS reduced transparency, reduced motion, and System appearance changes. The OS transparency test confirms the emulated media preference actually matches; unavailable support would be reported as skipped rather than passed.

New element-level bounding-box checks found that at 200% text, player buttons could extend beyond the viewport at 768, 1024 and 1280px even when document scrollWidth looked correct. Fractional grid tracks now shrink safely. A content-width container query uses the existing compact player presentation when enlarged controls do not fit. Regular-size layouts retain their normal transport presentation. No disabled playback controls were made functional, and navigation/player separation remains intact.

### Source files changed

- `src/design-system/theme.css`: centralized preference tokens and functional boundary token; dead tokens removed.
- `src/styles/reset.css`: obsolete contrast override removed; selected-state outlines respect keyboard focus.
- `src/styles/primitives.css`: functional input/button/search boundaries.
- `src/styles/frame.css`: compact navigation consolidation, appearance boundaries, enlarged player adaptation and logo target.
- `src/styles/discovery.css`: obsolete header selectors removed; sort-control boundary.
- `src/styles/track.css`: discussion and composer boundaries.
- `src/styles/pages.css`: review-ribbon consolidation without obsolete positional rules.
- `src/features/discovery/SearchEntry.jsx`: unmounted component removed.
- `src/components/Appearance.jsx`: stable label-in-name semantics and pressed-state description.
- `src/features/discovery/Collection.jsx`: label track links with their complete visible content.
- `src/components/Media.jsx`: explicit word boundaries between row number, title and subtitle, without visual layout changes.

Paths above are relative to `frontend/`. Product routes and API clients are unchanged.

## Design-system cleanup

Removed the unmounted `features/discovery/SearchEntry.jsx` (`CatalogSearchEntry`) and its unused `.headbar-search`/`.headbar` styles. Complete frontend searches found no live consumer. The actual Search page and query/filter behavior remain.

Removed dead tokens `--rail`, `--rail-gap`, `--headbar`, `--tab-height`. The old `--review-inset` token was only referenced by positional declarations overridden by the final static review-ribbon rule; those obsolete declarations and the token were removed together.

Retained `--dock`, `--mini-height`, safe-area and content spacing values: the existing player and track shell still use them. Compact navigation now shares one rule set, with tablet differences expressed as local values rather than duplicate selector blocks. Superseded small-width padding and active-state shadow declarations were removed. Review-ribbon definitions were consolidated to their effective existing static layout. The development guide's mobile brand typography was retained.

The work is scoped cleanup, not a rewrite of all CSS. Existing spacing/radius tokens, palette and shared material organization remain. Historical M1/M3/M4 documentation remains historical; this report documents the current milestone.

## Screenshot provenance

The six refreshed populated screenshots use the existing `scripts/test-track-backend.mjs` runner, `scripts/frontend_integration.py`, disposable PostgreSQL database, real Django requests, approved existing artwork fixtures and existing sign-in helper. No API response mocks or screenshot-only product data are introduced in this suite.

Exact repository paths:

- `frontend/docs/screenshots/global-redesign/track-light-375.png`
- `frontend/docs/screenshots/global-redesign/track-light-1440.png`
- `frontend/docs/screenshots/global-redesign/track-dark-375.png`
- `frontend/docs/screenshots/global-redesign/track-dark-1440.png`
- `frontend/docs/screenshots/global-redesign/account-authenticated-light-1440.png`
- `frontend/docs/screenshots/global-redesign/account-authenticated-dark-1440.png`

The same filenames, 960px browser viewport height and full-page capture mechanism are retained. Track captures assert actual artwork loading, track identity and discussion before capture. Account captures assert authenticated user identity. The test also opens the current appearance panel on real Account and audits its increased-contrast state; it does not obscure the six normal-theme evidence captures with that panel.

The remaining 40 shell/anonymous captures are deliberately retained from the preceding milestone, rather than silently recaptured as new populated evidence. Their controlled empty-response provenance remains unchanged. New normal/increased-contrast and 100%/200% viewport captures are test artifacts under ignored test-results. Original `frontend/design/originals/` exports are unchanged. No fixtures enter production source.

## References and visual review

Read the current requested [Apple Design Skill](https://github.com/dickwu/apple-design-skill/blob/main/SKILL.md), plus accessibility, layout, typography, color, designing-for-macos, liquid-glass, materials, motion, popovers and settings references, and `cross-platform.md`. The files were fetched directly from that repository, without adding a runtime dependency.

Applied guidance: `accessibility.md` / Vision, “Strive to meet color contrast minimum standards”; `layout.md` / Visual hierarchy, separate controls from content; `materials.md` / Liquid Glass, use effects sparingly; `motion.md` / Best practices, make motion optional; `settings.md` / Best practices, respect systemwide settings. These principles inform measurable contrast, opaque functional surfaces and retained native web controls. The user-requested persistent manual transparency choice supplements system preferences and does not override an OS request for reduced transparency.

The available conversation references include navigation, Found on Cosmos, Tahoe music controls and Light/Dark AVIF lens stills. Their established interpretation is preserved, not redesigned. The SoundCloud screenshot itself is not available here; its prior written direction remains context. Existing Home, mobile Home and Track Detail originals were inspected during the preceding implementation/audit, remain available, and are unchanged. This milestone's visual review compares the actual updated screens and retained design direction.

Retried all requested network resources: Liquid Glass Design home, Dynamo/Caffeina component, macOS Tahoe 26 and UI Modal Window gallery pages, plus MotionSites. Each returned proxy/tunnel HTTP 403. No review of those inaccessible pages or their source animation is claimed. This does not prevent a focused contrast/cascade correction based on the existing implementation and available images.

## Commands and verification scope

From `frontend/`:

```sh
npm run check
npm run build
CHROMIUM_EXECUTABLE_PATH=/usr/bin/chromium npm run test:e2e
CHROMIUM_EXECUTABLE_PATH=/usr/bin/chromium node scripts/test-auth-backend.mjs
CHROMIUM_EXECUTABLE_PATH=/usr/bin/chromium node scripts/test-discovery-backend.mjs
CHROMIUM_EXECUTABLE_PATH=/usr/bin/chromium node scripts/test-track-backend.mjs
```

`check` includes source validation, ESLint, Prettier, API contract drift, Vitest unit/component tests and production build. Build runs before browser/integration suites. Baseline and diagnostic failures were investigated; final results are listed separately below.

Normal and increased contrast are checked in both themes. Geometry and navigation/player controls are checked at 375, 393, 768, 1024, 1280 and 1440px at 100% and 200% text. Existing shell tests capture Home; route/form evidence includes Discover, Search and sign-in; real suites cover Track and authenticated Account. Keyboard checks cover navigation, appearance controls, menus, dialogs, sheets, forms and real track actions.

Local Chromium automation does not establish a physical-device screen-reader review, Safari rendering, deployment readiness, hosted CI success or hardened audio processing support. No isolation was weakened to run tests.

## Git delivery and limitations

Source commits:

- `8662cc508470e1ab94b6677e5ecb534945520f75` — contrast, boundaries, responsive transport fix and scoped cleanup.
- `211c8d0274626ed9aa1ace94169a0f7b3449bf82` — lens label-in-name correction.
- `0955cd003630db109b61ba5d4a2df74fb578b8df` — complete visible-content track labels and card/row unit regressions.

The final evidence/test/report commit is identified in the delivery message and branch history. Focused commits combine related stylesheet changes because accessibility and obsolete compact rules share files.

GitHub API preflight returned Forbidden. The web Actions fallback returned HTTP 404. These observations do not establish a hosted run result. PR creation and Actions listing are attempted during delivery; no hosted CI pass or PR URL should be inferred from the local results or a compare/create link. The final delivery message records that outcome. No merge is authorized or performed.

Other limitations: the remote design galleries and MotionSites remain inaccessible; Safari and physical-device assistive technology were not tested; normal translucent surfaces cannot be claimed to meet every possible background condition from a small set of checks. The original audio sandbox limitation is outside this frontend milestone and was not changed.

## Final local verification

| Check                                                        | Final outcome                                                             |
| ------------------------------------------------------------ | ------------------------------------------------------------------------- |
| Source validation, ESLint, Prettier                          | Passed                                                                    |
| API contract                                                 | 126 operations verified; unchanged                                        |
| Vitest unit/component suite                                  | 64 passed in 6 files                                                      |
| Targeted track/card unit file after word-boundary assertions | 13 passed; included in the 64-test total, not additional unique tests     |
| Production build                                             | Passed                                                                    |
| Shell, responsive and accessibility browser suite            | 44 passed, no skipped tests                                               |
| Real Django authentication                                   | 5 passed                                                                  |
| Real Django discovery                                        | 10 passed with expanded WCAG 2.1 A coverage                               |
| Real Django Track/Account                                    | 13 passed, including increased-contrast audits and six refreshed captures |
| Original design exports / backend / dependency declarations  | Unchanged                                                                 |

Total unique browser cases: 72 (44 shell/accessibility plus 28 real-backend cases). Final successful runs replaced diagnostic failures; assertions were not disabled. New failures exposed the player bounds and label-in-name/word-boundary issues described above. Local suites were rerun after the cloud execution connection recovered; the final populated evidence uses the corrected labels. The complete track/card unit file was additionally rerun using `npx vitest run src/features/track/track.test.jsx` after adding its DOM text-boundary assertions.

The final Track/Account captures were visually inspected for populated identity, artwork, discussion, account information and the retained neutral design. Only the six listed populated PNGs changed; other committed shell captures and all original exports were preserved.

Verdict: **PARTIALLY COMPLETE** for the full delivery request while GitHub API-dependent PR creation and hosted Actions inspection remain unavailable. The local implementation, cleanup, accessibility checks and real screenshot refresh are complete. No hosted result is reported as passed.
