# M11 Staff Moderation Console

Authorized staff open `/staff` after ordinary NOCTA authentication and confirm
their existing TOTP device. The internal console provides case review, case
history, assignments, report linking, confirmed account and content enforcement,
precise restoration, copyright review, independent appeal decisions and
read-only audit. Cases include safe report details and current revisions.
Copyright and appeal decisions use current case revisions from their own staff
read. Evidence is shown as unlinked text. Server confirmation drives all
decisions, enforcement and restoration.

The console follows the normal web application's SPA routing and trusted API
origin. Deploy the updated backend response contracts with the frontend.
Operators provision existing staff groups and TOTP devices through the
documented offline workflow. Public, Safety Center and restricted review routes
remain independent of staff access.

[Capabilities](M11_CAPABILITY_AUDIT.md) · [API mapping](M11_API_MAPPING.md) ·
[Security audit](M11_SECURITY_AUDIT.md) · [Design audit](M11_DESIGN_AUDIT.md) ·
[Release audit](M11_RELEASE_AUDIT.md)
