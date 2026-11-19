# M11 design audit

The console shares the NOCTA shell, floating navigation, player, theme and
component tokens. Its local workspaces use a horizontal wrapping navigation,
flat records and soft separators. A regular-width decision pane sits beside
the record summary and stacks underneath on narrow viewports. Case status is
always written out. UUIDs, evidence metadata and notes wrap at narrow widths.
Live feedback accompanies decisions, conflicts and expired verification.

The Apple Design Skill repository was available from the locally checked-out
copy. The implementation used Accessibility › Vision for 200% text testing,
Layout › Visual hierarchy and Adaptability for the responsive record layout,
Typography › Conveying hierarchy for headings and labels, Color › Best
practices for semantic theme colors, and the cross-platform guidance for CSS
and keyboard equivalents. Materials › Liquid Glass reserves the glass effect
for the existing capsule and modal. Modality › Best practices, Entering data
› Best practices, and Lists and tables › Best practices informed labeled
fields, discrete confirmation, visible dismissal and consistently aligned rows.

Live Apple HIG, Materials, Design Resources, and WWDC25, the Liquid Glass
gallery and its three requested references, and MotionSites returned HTTP 403
from the workspace proxy. Prior NOCTA M7–M10 work and the Apple Design Skill
mirrors were the accessible visual references. Motion remains restrained,
using the existing controls and reduced-motion support.

The browser matrix captures 17 states per viewport and appearance combination
at 375px, 768px and 1440px, including case detail at 200% text. Visual inspection
compared the M7 profile, M8 activity, M9 Studio and M10 report views with M11's
navigation, case history, queues, permissions and confirmation surfaces.

[Screenshots](screenshots/m11/)
