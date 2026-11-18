# M9 design audit

## Baseline

The approved M7 refined application and M8 screenshots are the visual source of
truth, alongside `docs/APPLE_DESIGN_LANGUAGE.md`. The M7 mobile light profile and
M8 desktop dark notification examples were inspected before implementation.
The Apple design skill and its materials/accessibility/forms/loading guidance
were consulted. Existing repository reference analysis is retained; this report
makes no claim that a new live reference video was accessible.

## Implementation

Studio is a contextual Account destination, with a small local text navigation
for Overview, My tracks and Upload a track. The global capsule, destinations,
player dock and existing pages retain their geometry. There is no new global
navigation slot, sidebar, bottom bar, analytics dashboard or marketing hero.

The work uses the existing neutral dark/white palettes and semantic danger/accent
controls. Frosted material stays in the existing shell and dialogs. Working
surfaces are readable, flat forms and separated track rows, using existing
spacing, type, touch size and radius tokens. There is no new blur or shadow
stack. SurfaceDialog provides the existing focus trap, Escape/dismiss behavior,
focus restoration, backdrop and destructive confirmation treatment.

Track artwork uses the existing Cover dimensions and authenticated image/blob
pattern for private drafts. Local file previews are labelled as unsaved and use
revoked object URLs. Audio previews use the existing M5 controls and player.
Transfer has native progress semantics: only actual loaded/total bytes produce a
percentage; unknown length stays indeterminate. Worker processing has a text
state, never a fabricated percentage or completion animation.

Studio CSS is scoped to its page, forms, rows and actions. Mobile rows wrap with
min-width:0; titles and long feedback wrap. Inputs, file controls and actions fit
their available width. No overflow-hiding rule masks layout failures. Existing
prefers-reduced-motion behavior is inherited; Studio adds no motion dependency.

## Evidence

`docs/screenshots/m9/` records real disposable backend tracks at 375/768/1440,
both appearances, plus enlarged text. The browser suite asserts horizontal fit
and audits critical/serious accessibility findings with axe. Its upload/processing
captures pause only that run's worker via process signals and gate an actual
network request without replacing its response. The release report records the
final capture count and results after inspection.

Final evidence contains 108 captures (16 states plus two enlarged-text views per
size/appearance combination). All six visual scenarios pass. Representative
captures were inspected at each size and both appearances, including preview,
ready/failure, publication confirmation and 200% text. The initial mobile
file-input overflow was traced to its native intrinsic width and corrected with
scoped explicit width/min-width/max-width. No navigation redesign was needed.
