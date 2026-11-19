# M10 design audit

M7 profile refinement, M8 notifications, and M9 Creator Studio supply the visual
baseline. The implementation used their actual screenshots alongside the
approved visual redesign and Apple-informed design language. The normal Safety
Center uses the existing capsule and player shell and a wrapping, local
text navigation similar to Studio. Restrictions and histories use flat rows and
dividers. Contextual actions reuse ActionMenu and SurfaceDialog.

The cached Apple Design Skill and HIG mirrors informed materials, typography,
layout, accessibility, form entry, lists and modality. Materials › Liquid Glass
reserves material for functional controls and navigation. Modality › Best
practices supports a focused task with a clear dismissal action. Entering data ›
Best practices supports labeled, constrained controls and useful validation.
The existing modal handles Escape, keyboard focus and restoration. Status and
errors are announced by text. The standalone review route uses the same theme
tokens with a simplified header and an explicit appearance control.

The host returned HTTP 403 on the live Apple HIG, Apple Resources, WWDC25,
Liquid Glass Gallery including Dynamo/Caffeina, Tahoe and Modal, and MotionSites
requests. The review used the mirrored skill and the existing M7 reference audit
for the prior material observations. Those sources and the actual NOCTA
screenshots were accessible. No new live reference review is claimed.

The browser suite generates eighteen required states plus a restrictions view
at 200% text for each of six viewport and theme combinations. Fixtures are
disposable server records and images are captured from the real browser. The
visual review checked the six sets against the M7 profile, M8 unread activity
and M9 overview baselines for navigation, spacing, modal hierarchy and theme.
[Visual evidence](screenshots/m10/)
