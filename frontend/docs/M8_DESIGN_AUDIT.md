# M8 design audit

The approved source of truth is M7 refinement `0d7fc4d`, now in main `c6c8d11`.
Read M7_REPORT, M7_DESIGN_AUDIT, M7_REFERENCE_IMPLEMENTATION_AUDIT,
M7_DESIGN_REFINEMENT_REPORT and the root `docs/APPLE_DESIGN_LANGUAGE.md`; inspected
actual M7 and M7-refinement screenshots. The requested frontend design-language
path does not exist; the canonical root file is preserved.

Reuse the Apple Design Skill and accessible mirrored HIG already reviewed in M7:
materials.md › Liquid Glass: “Don't use Liquid Glass in the content layer.”
Notifications are flat editorial rows with real identity, target and timestamp.
Navigation's existing material is the functional layer; no new blurred card or
second design system. accessibility.md and layout.md guide explicit read/unread
text, aligned artwork, wrapping identities and standard labeled controls.
The prior audit records inaccessible official HIG/Resources/WWDC/gallery/MotionSites
links. M8 does not claim new live gallery/video inspection or native glass shaders.

## Fixed design and extension

Theme palette, typography, spacing, radii, materials, existing navigation/player/
queue/library/profile/discovery CSS remain the approved M7 implementation.
M8 adds only feature CSS plus a relative positioning context for an absolute
6px unread indicator on the existing navigation settings control. No horizontal
slot is added: Notifications is a link inside its existing popover. This preserves
capsule width, height, position, touch targets and all four existing destinations,
account access and appearance behavior at narrow widths and 200% text.
The indicator has a screen-reader description and full count; popover count caps
at 99+ while the page displays the actual count. Unread state also has text.

The page uses a bounded heading, existing outline Action, two native labeled
selects, compact rows and shared CollectionState/Notice loading, error and empty
states. Actor avatars and artwork use Cover and real media URLs. Rows have no
background glass or novelty animation. Long labels wrap; actor/target navigation
uses real internal links. Purple is limited to the unread dot and existing focus.
Read actions contain their visible label in the accessible name.

The existing Track page changes only when an explicit notification comment query
is present: an existing-policy API detail is displayed in the Conversation area.
It does not play, seek, remount or replace audio. Other Track views keep their
existing composition.

## Verification and evidence

`frontend/docs/screenshots/m8/` contains actual isolated-Django-backed captures at
375/768/1440px in both themes: empty, unread, read, filtered, navigation entry.
The browser suite audits populated notifications with axe, checks overflow and
verifies real row navigation and playback continuity. Loading/error evidence is
captured by delaying/aborting actual requests, never supplying fake response data.
M7 screenshot folders remain unchanged. See M8_REPORT for completed commands and
browser/device limits; viewport emulation is not physical-device evidence.
