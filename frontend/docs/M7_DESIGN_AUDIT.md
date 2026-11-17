# Design review: M7 public profiles and social discovery

## Summary

Web React application for listeners and music creators. Thesis: identity anchors
a personal music space; music remains primary, and social context stays quiet.
Use NOCTA's existing typography, neutral semantic tokens and floating navigation.
No prototype images or the prior pastel image-generation concepts enter this UI.

## References reviewed before implementation

Apple Design Skill at github.com/dickwu/apple-design-skill: local external checkout
SKILL.md, AGENTS.md, hig-lookup guidance, cross-platform.md, relevant layout,
typography, color, accessibility, materials, collections and modality references.
Apply its accessibility, conventions, craft, interaction and writing review lenses.
Materials › Liquid Glass: “Don't use Liquid Glass in the content layer.” Profile
identity, biography, track rows and activity stay flat; functional navigation and
existing transient dialogs keep their established materials.
Modality › Best practices: “Present content modally only when there's a clear
benefit.” Followers/following are regular shareable page sections, not nested
modals. Follow feedback appears inline without interrupting playback.

Direct requests to HIG root, Materials, Apple Design Resources, WWDC25/219,
liquidglassdesign.com root and the Dynamo/Caffeina, macOS Tahoe 26 and modal URLs,
and motionsites.ai all returned proxy tunnel 403. They were not viewed. Mirrored
HIG guidance is distinguished from live official pages; no gallery/video-derived
claims. Existing NOCTA M3/M4/M5/M6 source, design audit and screenshots are the
product references; no unrelated design system is introduced.

## Existing patterns and relevant gaps

Preserve ShellFrame, FloatingNavigation, TransportBar, Cover/ArtistTile,
TrackCard/LibraryTrack, Action, CollectionState, native dialogs, scoped auth/query
architecture, single M5 audio owner and M6 like/playlist actions. Current artist
links lead only to filtered Discover, and profile search results are inert.
M7 gives them real profile destinations. Track comments can link their real
username authors. No account/email/verification information is made public.

## Planned composition and responsive behavior

Desktop: a bounded avatar beside an editorial name/@username/biography block;
follow or own-profile context sits alongside it. Counts link to relationship
sections. Below: clear local links to uploads, credits, followers, following and
activity, followed by a full-width music-first list. These are in-page profile
sections, not competing global navigation. Feed is a distinct chronological list
with authors, event verbs, linked targets and timestamps, not music-card discovery.
Mobile: identity and controls stack, avatar scales down, long names/biographies
wrap and action rows retain touch targets. Tablet keeps the same tasks with
fluid spacing. Local links wrap at narrow widths and enlarged text sizes.

## Tokens, typography and materials

Reuse theme.css unchanged: canvas/panel/ink/ink-secondary/line, existing type
scale, system font and spacing. Dark/light appearances resolve through existing
Appearance. No new palette, font, animation library, sidebar or bottom tabs.
Reserve purple for established likes/selection; follow is a neutral semantic
pressed control with explicit text. No fake badges/statistics or decorative cover
banner unsupported by backend fields. Glass appears on existing functional
surfaces only; opaque/high-contrast/reduced-transparency fallbacks remain intact.

## Accessibility and review plan

Label avatar and action controls; preserve semantic links/buttons, visible focus,
status/alert messages and section headings. All functions remain available by
keyboard and touch. Keep body copy readable, biography width bounded, names
wrappable and targets at least the shared 44px control size. Motion uses existing
brief CSS feedback; respect reduced motion. Loading, empty, missing-image,
unavailable, mutation error and retry states must be visible. Test real profile,
follow, relationships, activity, M5 and M6 flows with isolated Django/PostgreSQL,
Chromium, responsive viewports, both themes and axe; inspect actual captures.
Physical devices and screen readers must remain explicitly unverified unless used.

## Implemented review findings

Actual Chromium/axe/keyboard checks and screenshot review informed two refinements:
stack the identity header on constrained tablet widths to preserve enlarged text,
and reserve play-control space with two-line track metadata on profile rows.
The existing Cover accepts a person fallback for missing/failed profile images;
music artwork retains its original fallback. Shared NOCTA type/color/material
rules remain unchanged. Representative mobile, tablet, desktop and feed captures
were inspected; no generation-model concept images were used as implementation
or test evidence. Physical-device and screen-reader review remain unperformed.
