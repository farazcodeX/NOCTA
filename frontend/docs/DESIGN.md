# Approved design translation

## Sources and limits

Inspected all ten supplied PNGs: desktop Home, Playlist, Track detail, Foundations; Mobile web Home and Now Playing; iPhone Home, Now Playing, Queue sheet and Search. The source archive contains raster screens only, without editable layers, named font files, standalone artwork/icons, measurements for breakpoints, or a machine-readable token specification. Original PNGs are preserved without alteration in `design-reference/`; its manifest maps the numbered files back to their actual names and hashes.

`Foundations.png` is authoritative for the palette and typography scale. Desktop Home and iPhone Home drive this milestone's shell. Playlist and Track detail informed reusable track rows, typography and the optional future supporting region; no track-detail or playlist feature is claimed. Player and Queue screens inform placement and sheet materials; actual playback, queue manipulation, waveform and media tickets remain later milestones.

The three requested gallery pages could not be inspected: each returned `Tunnel connection failed: 403 Forbidden` under the cloud environment network policy:

- https://liquidglassdesign.com/gallery/liquid-glass-component-dynamo-caffeina
- https://liquidglassdesign.com/gallery/liquid-glass-macos-tahoe-26
- https://liquidglassdesign.com/gallery/liquid-glass-ui-modal-window

No inaccessible gallery content has been invented or represented as reviewed.

The user-requested [Apple design skill](https://github.com/dickwu/apple-design-skill/blob/main/SKILL.md) and ten selected reference pages were read: accessibility, layout, typography, color, designing-for-ios, tab-bars, liquid-glass, materials, sheets and cross-platform. Applicable principles translate to web semantics, CSS media queries, native HTML dialogs, keyboard focus and safe-area insets. Native iOS APIs, App Store compliance, SF Symbols and actual native Liquid Glass are not claimed.

## Tokens

| Role                           | Approved value                    |
| ------------------------------ | --------------------------------- |
| Background                     | `#09080D`                         |
| Surface / Surface 2 / Elevated | `#111018` / `#171421` / `#1F1929` |
| Border                         | `#302A3A`                         |
| Text / Text 2 / Muted          | `#F7F5FA` / `#AAA4B5` / `#777181` |
| Primary / Bright / Lavender    | `#8B5CF6` / `#A78BFA` / `#C4B5FD` |
| Tint                           | `#2D2042`                         |

Status colors were sampled from the status dots in Foundations: success `#43DE82`, error `#FA6B6E`; primary/lavender/text-2 distinguish uploading/processing/draft alongside text labels. Warning `#F4C76B` is explicitly supplemental: no warning swatch was supplied. The exact approved muted token is retained for decoration/disabled use; readable secondary content uses Text 2.

Approved type sizes: Display 56, Page 32, Section 22, Track 16, Artist 14, Metadata 13 CSS pixels, expressed in rem. The source does not identify a font family; a platform system sans-serif stack is an explicit implementation choice, with no invented approved-font claim. Font files were not supplied. Lucide provides one consistent SVG icon vocabulary because original vector icons were not supplied. The NOCTA wordmark uses text; the small browser favicon is a supporting N mark, not a claimed original logo asset.

The source screens are at 2x export scale. Measured desktop proportions become a 240px sidebar, approximately 84px header/player region, 12px sidebar inset, and content starting near 284px. Shared spacing follows a 4px base; radii, touch targets, elevations and layouts are centralized in `src/styles/tokens.css`. Breakpoints at 768px (mobile shell) and 1024px (compact desktop) are implementation choices inferred from the supplied layouts; no intermediate tablet layout was supplied. Layout scales through rem and available width rather than user-agent detection.

## Component and shell fidelity

Desktop keeps the left NOCTA sidebar, three main navigation entries, playlist region, top search field, main content region and full-width persistent player dock. Home preview preserves the six compact mixes, five-card recommendation/release rows, colors and metadata hierarchy.

Mobile implements the iPhone composition: Home heading, trailing circular actions, large featured region, horizontal recommendation strip, track list, pill mini-player and five-item floating tab bar. This follows the supplied iPhone Home rather than shrinking desktop or using the flatter three-tab Mobile web export. Mobile web exports were also reviewed as browser-specific precedents. Browser safe areas use `env(safe-area-inset-*)`; no fake status bar, Dynamic Island, keyboard or phone frame is drawn.

Sample artwork SVGs reproduce the circles/blocks in the provided PNGs. They are explicitly reconstructed preview assets, not extracted original masters or production catalog media. All approved sample names and artwork imports live under the development-only foundation module. Production renders neutral artwork fallback and empty states until real data arrives.

## Glass and accessibility

Apple skill `materials.md › Liquid Glass`: “Don’t use Liquid Glass in the content layer.” The Foundations export says content, rows and artwork stay on solid dark surfaces, and reduced transparency falls back to `#1F1929` with `#302A3A` border. Implementation follows those rules: glass only on floating navigation/player and modal/drawer/sheet surfaces, with a modest blur, neutral dark fill, edge highlight and saturation boost. There are no animated refraction filters or full-screen blurs. The web result approximates the supplied material; it is not Apple's native refractive renderer or automatic luminance adaptation.

CSS handles reduced motion, increased contrast, reduced transparency where the browser exposes that media query, forced colors and lack of backdrop-filter support. The component preview offers an opaque-material toggle for manual review. Safari does not reliably expose the OS Reduce Transparency setting to web pages; increased contrast supplies an additional opaque path. Native OS-setting parity requires a later native app or a product accessibility preference; it is not claimed here. The approved dark identity is retained, rather than inventing an unapproved light theme.

Controls use 44px minimum targets, visible lavender focus rings, labels on icon actions, explicit unavailable states, keyboard tab navigation, and text alongside colored statuses. Native dialog supplies real focus containment, Escape and inert background; the shared overlay restores trigger focus and offers an explicit Close button. A bottom sheet also supports downward handle swipe. This is a single-height scrollable sheet foundation, not a finished multi-detent queue experience. Tooltips dismiss with Escape; dropdowns support arrows/Home/End/Escape and restore focus. No gesture is the only exit.

## Visual review

`docs/verification/` contains actual browser renders of the live shell and approved sample preview. Fidelity review compares desktop geometry and the iPhone composition against source PNGs. Honest production empty states differ intentionally from the populated mockups; the development preview makes populated visual review possible without shipping fake music. Minor differences remain in font metrics, icon shapes and CSS glass optics because original font/icon/vector material sources were not provided. Cross-device Safari/WebKit and real iPhone safe-area behavior still require device validation; Chromium viewport tests do not establish native fidelity.
