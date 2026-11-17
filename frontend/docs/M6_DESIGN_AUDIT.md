# Design review: M6 Library and playlists

## Summary

Thesis: make saved music easy to return to, with artwork establishing collection
identity and quiet track actions preserving the listening experience. React web;
Apple principles apply, native tab/sidebar conventions do not replace NOCTA's
explicitly required floating capsule. Review covers code, Chromium screenshots
and axe checks, not physical devices or screen-reader use.

## Sources actually inspected

1. [Apple Design Skill](https://github.com/dickwu/apple-design-skill): cloned outside
   the checkout; read SKILL.md, AGENTS.md, hig-lookup.md, cross-platform.md and
   relevant accessibility/layout/typography/color/designing-for-ios/materials/
   liquid-glass/collections/modality references. Its review sequence is used here.
2. Official HIG root and designing-for-ios: direct requests blocked by proxy 403.
   Relevant text was available in the GitHub mirror; no claim of viewing the live site.
3. Official Materials: direct request blocked 403; mirrored materials.md and
   curated liquid-glass.md inspected. “Liquid Glass forms a distinct functional
   layer for controls and navigation elements” (materials.md, Liquid Glass).
4. Apple Design Resources: blocked 403; assets were not downloaded or copied.
5. WWDC25 session 219: blocked 403; video/transcript not viewed. No optical
   simulation or physical-material fidelity is claimed.
6. liquidglassdesign.com and the Dynamo/Caffeina, macOS Tahoe 26 and Modal gallery
   URLs: all blocked 403. No gallery-derived decisions are claimed.
7. motionsites.ai: blocked 403; no examples viewed. Existing NOCTA motion retained.
8. NOCTA theme.css, primitives, navigation, SurfaceDialog, media/track components,
   existing screenshot inventory and the M6 screenshots were inspected.
9. M2 session/client/cache boundary, M3 collections/pagination, M4 track detail and
   M5 reports/player/queue controls were inspected. Existing workflows preserved.

## What works

- Functional materials stay on navigation/dialogs. Playlist cards and track rows
  have no blur. This implements liquid-glass.md, The two layers: content is not glass.
- Existing neutral tokens, system font, icon system and semantic accent roles
  remain. Unlike is text plus pressed state; purple alone never carries state.
- Artwork/title establish identity; description uses bounded readable width.
  Responsive CSS stacks the hero on narrow screens instead of shrinking desktop.
- Native dialog, labelled inputs, explicit close/cancel, focus return and focus
  trap are reused. modality.md, Best practices: “Always give people an obvious
  way to dismiss a modal view.” Dirty form dismissal asks before discarding input.
- Reorder uses named up/down buttons that work by touch and keyboard. Mutation
  results have status/alert semantics. Existing reduced-transparency/high-contrast
  material fallbacks remain; hover movement is disabled under reduced motion.

## Improvements and limits

- Medium: per-track metadata reads enrich playlist item responses (which only
  contain title/UUID), adding request volume. Keep paginated loading; a richer
  server item serializer could reduce it in a separately measured optimization.
- Medium: the picker pages visible collections, then filters explicit edit
  capabilities. A dedicated server editor filter would improve large libraries.
- Private playlist artwork reuses the track-detail authenticated raster-blob pattern, with object URL cleanup. No remote image transport or credential URL.
- Screen-reader testing, Safari/Firefox and physical touch devices remain unverified.

## Components and responsive strategy

Preserved: ShellFrame/FloatingNavigation, Action, Field, SurfaceDialog, Cover,
TrackCard, CollectionState, PlayTrack, QueueTrack, PlayerProvider and query client.
New: Library, PlaylistDetail, PlaylistForm, LikeTrack, AddToPlaylist, scoped query
helpers. Flat artwork grid, full-width track rows and wrapping actions avoid a
CRUD dashboard. Glass is reused only through SurfaceDialog and existing navigation.
No new font, animation library, theme or color token. Touch targets use the shared
44px controls. Test mobile overflow and actual rendered axe results, not estimates.
