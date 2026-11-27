# NOCTA website — Apple-informed design language

The user approved M7 refinement `0d7fc4d` as NOCTA’s permanent visual direction.
Future milestones extend this existing system and its screenshots; they do not
replace its palette, capsule navigation, materials or overall design.

M24 updates navigation placement for the desktop-first listening experience.
At 64rem and above, the same destinations occupy a persistent left rail.
Smaller windows retain the floating capsule. Public artwork may color editorial
headers under a strong scrim. Navigation, player and dialogs retain the shared
glass material and its accessibility fallbacks.

Written before component changes in the M7 reference-refinement pass. This is a
React website across desktop/tablet/mobile, not an iPhone-only/native app.
Starting feature HEAD: f98f83edc9d2787fec7306da4929aa0a758b7b2f. Fetched main is
77755cc8afa1f1e4ffafbc3fc410a404e185cc5c (M7 merge #22); its application tree equals
the feature tip. Continue on the existing branch, without merging or creating a PR.

## Sources and decisions

Read Apple Design Skill SKILL.md and relevant mirrored HIG references from the
external [dickwu/apple-design-skill](https://github.com/dickwu/apple-design-skill/blob/91e15664896f6f27e75dcf1414d1226cb95fa167/SKILL.md) checkout
at commit `91e15664896f6f27e75dcf1414d1226cb95fa167`. HIG citations below
refer to its `references/hig/` files. The review order is accessibility,
platform translation, visual craft, interaction, then writing. This website keeps
NOCTA's explicit horizontal capsule; native sidebar/tab conventions do not override
that product instruction. No new design system, font or animation dependency.

- materials.md › Liquid Glass: “Don't use Liquid Glass in the content layer.”
  Keep artwork, profiles, biographies, track rows, forms, comments and activity
  surfaces opaque/flat. Navigation, player, transient sheets and menus use material.
- layout.md › Visual hierarchy: “Order content by relative importance.” Shorten
  the profile identity footprint so music is reachable earlier, align metadata,
  statistics and the follow action, and keep biography legible without fake banners.
- typography.md › Conveying hierarchy: scale/weight/spacing carry hierarchy;
  system-style type stays, metadata recedes without low-contrast muted text.
- color.md › Best practices: colors work in light/dark/increased contrast. Keep
  existing neutral tokens and reserve purple for existing interaction states.
- accessibility.md › Vision: support at least 200% text and alternative state cues;
  preserve names, keyboard behavior, visible focus and 44px targets.
- motion.md › Best practices: “Add motion purposefully, supporting the experience
  without overshadowing it.” Brief tactile feedback, no continuous shimmer,
  parallax, blur animation, scroll-jacking or delayed interaction.
- playing-audio.md: audio remains the foreground task. Existing single M5 player,
  queue, seeking and media behavior stay; a visual refinement does not own audio.
- sheets/modality/menus/buttons/search-fields: simple short tasks, clear dismissal,
  standard input semantics, deliberate action hierarchy and concentric geometry.
- dark-mode.md: two considered appearances rather than raw inversion. Existing
  optional website appearance controls remain despite native-only advice against
  app-specific switches; the web product already supports system preference.

Actual user image observations and implementation targets are recorded separately
in frontend/docs/M7_REFERENCE_IMPLEMENTATION_AUDIT.md. The Cosmos raised lens,
Tahoe player, Snooze waveform/card, music navigation lens and green Send button
are visible in the supplied conversation screenshots. All five AVIF images from
refference_images.zip were decoded only for inspection: dark smoky glass over
lettering; white droplets; dark droplets; woven monochrome type with a lens;
white type with multiple lenses. Never copy their lettering, rainbow saturation
or signatures into NOCTA. No supplied Apple Music Now Playing/Queue video file is
available in this task: do not claim to have watched one. Earlier generated blue/
pink/green concepts are generated studies, not implemented-app or Apple evidence.

Live Dynamo/Caffeina, macOS Tahoe and modal gallery requests, official Materials
and MotionSites album-release URL returned proxy tunnel 403. The Tahoe screenshot
is still inspectable independently; the blocked Dynamo/modal pages are not.

## Existing-token table and planned additions

| Role                     | Dark                                     | Light                             | Rule                                                                              |
| ------------------------ | ---------------------------------------- | --------------------------------- | --------------------------------------------------------------------------------- |
| Canvas                   | #08090A                                  | #F3F2EE                           | Existing canvas, unchanged                                                        |
| Content                  | #111214                                  | #F8F7F3                           | Solid content layer                                                               |
| Elevated/secondary       | #18191C / #202124                        | #ECEBE6 / #E6E5DF                 | Existing panels, no competing palette                                             |
| Text                     | #F5F5F3                                  | #191918                           | Primary readable type                                                             |
| Secondary text           | #AAA9A5                                  | #666660                           | Existing accessible labels, do not restore lower-contrast caption colors          |
| Accent                   | Existing purple/lavender roles           | Existing purple roles             | Likes, focus, selected state only                                                 |
| Regular material fill    | rgba(24,25,28,.94)                       | rgba(248,247,243,.96)             | Readable scrim even over adversarial white/black content                          |
| Material blur/saturation | 20px / 1.12                              | 20px / 1.12                       | Single filtered plane, not multiple nested blurs                                  |
| Rim                      | 8% white highlight / edge roles          | Existing highlight/edge roles     | Lit upper edge, weaker lateral edge, shaded lower lip                             |
| Depth                    | Small contact + broad low-opacity shadow | Same hierarchy with lower opacity | No dark cast shadow under content cards                                           |
| Type/space/radius        | Existing --font/--s*/--r*                | Same                              | Rem-based readable content, continuous pill controls, panel/small radius families |
| Feedback                 | 160–220ms, existing easing family        | Same                              | Transform/opacity/shadow only, interruptible                                      |

These are CSS approximations of optical cues, not native Apple shaders or a claim
of pixel-accurate physical refraction. Regular material protects text; the rim and
selection lens convey depth without refracting text or stacking transparent cards.
Test alpha compositing against white/black extremes and inspect actual controls.

## Reusable component rules

1. One material recipe in existing reset/theme CSS, inherited by navigation,
   player, SurfaceDialog and ActionMenu. No separate glass utility system.
2. Selected navigation has a raised lens-like surface with fine top/lateral light;
   keep the capsule position/routes. Restore readable labels where space permits.
3. Neutral actions have a clear filled/plain/outline hierarchy; contextual icon
   controls do not all need the same heavy ring. Selected follow is explicit text
   plus pressed state. Inputs and forms remain solid inside their functional shell.
4. Profile identity uses music-like artwork proportions, a strong name and quiet
   username; metadata and music align. Missing image/long biography still work.
5. Music rows reserve room for actual play actions and bring secondary controls
   closer to the row where space permits, without removing M5/M6 actions.
6. Queue remains the existing accessible dialog; give it a restrained sheet-like
   geometry and spacing. Do not create an expanded competing player or fake state.
7. Local profile sections remain local links; any selected grouping is grounded,
   not another blurred navigation stack. Content and artwork get no glass effect.

## Motion and accessibility contract

Existing native focus/escape/trap/return behavior stays. All controls retain 44px
hit regions. Focus uses existing accessible purple/contrast rings, never shadow
alone. Press feedback is brief; loading/status/error still have textual semantics.
Reduce Motion removes animated translations, shimmer and entrance motion; state
changes remain immediate.

No backdrop-filter support: opaque fill and border are the default; enhanced
material lives only inside @supports. Reduce Transparency, user data-opaque,
Increase Contrast and forced-colors explicitly reset blur, gradients, reflections
and shadows. Forced colors use system colors. Regular material must pass AA for
text over worst-case underlays, not only the site background. Do not infer
cross-browser or physical-device success from Chromium captures.

## Before/after review plan

Capture real isolated Django-backed Home, Discover, Search, Track, Library,
Playlist, Account, public profile, relationships, feed and auth screens. Both
appearances at 375/768/1440px, plus glass-off variants; inspect meaningful player,
follow and dialog states. Baseline captures precede component edits. Add real
fallback, contrast, reduced-motion/focus and overflow assertions; rerun the existing
behavioral suites. Preserve earlier milestone images. Record any inaccessible
references and untested browsers/device scenarios rather than asserting parity.
