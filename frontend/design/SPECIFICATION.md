# Preserved NOCTA visual specification

The approved product design is the source of truth. The application does not introduce a replacement design direction.

## Provenance

All ten unmodified PNG exports are retained under `originals/` with their original filenames. `manifest.json` records the original filename, prior normalized reference filename and verified SHA-256 for each file. The PNGs were saved before the old frontend branch was deleted. The prior design handoff notes are retained verbatim under `archive/previous-design-notes.md` for preservation; its implementation-specific descriptions are historical, not instructions or architecture for this rebuild. No old source code, generated types, tests, build configuration or architecture document was copied.

Reinspected: desktop Home, Playlist, Track detail, Foundations; Mobile web Home and Now Playing; iPhone Home, Now Playing, Queue sheet and Search. Desktop Home drives the desktop shell; iPhone Home drives the distinct responsive mobile composition. Other screens inform the reusable media rows, floating player placement, search presentation and dialog/sheet material. Their feature functionality is deferred.

## Exact palette and typography

| Role                             | Value                             |
| -------------------------------- | --------------------------------- |
| Canvas                           | `#09080D`                         |
| Panel / soft / raised            | `#111018` / `#171421` / `#1F1929` |
| Borders                          | `#302A3A`                         |
| Primary / secondary / muted text | `#F7F5FA` / `#AAA4B5` / `#777181` |
| Purple / bright / lavender       | `#8B5CF6` / `#A78BFA` / `#C4B5FD` |
| Purple wash                      | `#2D2042`                         |

Foundations lists Display 56px, Page 32px, Section 22px, Track 16px, Artist 14px and Metadata 13px. These are rem tokens. The desktop Home screenshot measures approximately 40px for its greeting; that screen-specific value is separate from the 32px general page-heading token. The iPhone Home heading measures 34px. System sans-serif is used because no named font specification or actual font files were supplied. Font metrics can vary across platforms; no original-font match is claimed.

The status dot colors follow the source: purple uploading, lavender processing, green ready, red failed and gray draft, always with text. The unused warning token is explicitly supplemental because no warning swatch was supplied. Readable secondary text uses `#AAA4B5`; the lower-contrast muted token is not used for ordinary body copy.

## Layout and assets

The source images are 2x exports: desktop Home is approximately 1440 CSS pixels wide, iPhone Home 393 CSS pixels. Desktop retains the 240px sidebar with 12px inset, approximately 84px header/player, main content beginning near x284, three-column compact mixes, five-column card sections and persistent dock. Compact desktop adapts at 1120px using a 192px rail and three-column card shelves; no original intermediate tablet export exists. Mobile begins below 768px and uses its own Home heading, circular actions, featured composition, horizontal recommendation strip, track rows and five-tab floating navigation.

Mobile horizontal content padding is 24px; card width 132px; featured surface approximately 190px high. Shared spacing uses a 4px base. Radius, outlines, shadows, surface roles, control sizes, motion, safe areas and glass settings are centralized in `src/design-system/theme.css`. Breakpoint thresholds are implementation decisions derived from available space and are documented here instead of presented as supplied measurements.

The six small SVG artworks were redrawn from the original simple blocks and circles. They are development reference images, not original vector masters or a production music catalog. SVG navigation/action symbols were newly authored for this rebuild; no original icon files were supplied. Reference imports are isolated to the development review module.

## Apple and Liquid Glass sources

The user-requested [Apple design skill](https://github.com/dickwu/apple-design-skill/blob/main/SKILL.md) was applied. Its accessibility, layout, typography, color, iOS, tab-bar, sheet, material and cross-platform references inform the web translation. Native menu bars, SF Symbols, native iOS APIs or a native app are not claimed.

`materials.md › Liquid Glass`: “Don’t use Liquid Glass in the content layer.” The supplied Foundations export also explicitly keeps tracks/artwork/content solid and specifies an opaque `#1F1929` fallback with a `#302A3A` border. The rebuild follows those source rules. Navigation, the floating player and transient presentations use restrained glass; lists/cards/page backgrounds do not. No broad animated blur or refractive filter is introduced.

All three exact requested gallery resources were retried during this rebuild and returned `Tunnel connection failed: 403 Forbidden` under the environment network policy:

- https://liquidglassdesign.com/gallery/liquid-glass-component-dynamo-caffeina
- https://liquidglassdesign.com/gallery/liquid-glass-macos-tahoe-26
- https://liquidglassdesign.com/gallery/liquid-glass-ui-modal-window

Their inaccessible contents were not invented. Material guidance comes from the approved original PNGs and accessible Apple skill. CSS approximates blur, neutral translucency, edge lighting and saturation. It does not reproduce native optical refraction or automatic content-luminance sampling.

## Accessible materials and interaction

Opaque materials are used if backdrop-filter is unavailable, reduced transparency is exposed by the browser, increased contrast is requested, or an explicit review toggle is active. Forced colors preserve control edges. Reduced motion removes animation/transitions. Safari's ordinary web APIs do not guarantee OS Reduce Transparency propagation; a native application or later product preference is needed for full parity. This is a recorded web limitation, not a claimed native feature.

Controls have 44px minimum hit targets, semantic names, visible lavender focus and keyboard operation. Text can enlarge to 200%; a measured tab-bar height prevents the mini-player from overlapping growing navigation. Safe-area CSS variables reserve the browser-exposed insets. Dialogs use the native top layer with deterministic Tab cycling, explicit dismissal, Escape, focus return and body-scroll restoration. Bottom sheets also support a downward handle gesture. The foundation has one scrollable sheet height, not full native detents or a queue implementation.

## Browser comparison

Actual screenshots in `docs/screenshots/` were reviewed against the preserved source screens. At 1440px the review preserves rail/content alignment, greeting scale, quick-mix layout, artwork grid, purple hierarchy and full-width dock. At 393/375px it preserves the dedicated iPhone header, feature panel, horizontally scrolling card strip, track list and two floating bottom surfaces. The visible development-only sample notice occupies unused header space.

Recorded differences: unavailable navigation/actions are explicit, source assets without vector/font masters are reconstructed, intermediate viewport layouts are inferred, and web CSS glass has different optics from native iOS. Production has honest empty states because live catalog/auth/playback integration is not part of this task. Automated Chromium results do not establish physical iPhone/Safari fidelity or a complete screen-reader audit.

## M4 implementation notes (2026-11-12)

The preserved Track detail export supplies the desktop artwork/identity composition.
The implemented route `/track/:trackId` uses actual track, artist, comments and
repost data. The waveform and playback controls in the original remain M5.
Mobile stacks artwork/identity with flow-based discussion, safe-area clearance and
keyboard-aware navigation. Functional action/composer surfaces use restrained
layered glass; the content remains solid and readable. Reduce Transparency and
system accessibility preferences provide opaque alternatives.
See [M4 reference mapping](../docs/M4_TRACK_DETAIL.md) for every supplied reference,
access limitations and implementation decisions. Original exports are unchanged.
