# M11 security audit

The staff workspace starts behind the ordinary authenticated account boundary.
The only step-up is `staff_mfa_create` using an existing provisioned device.
Django owns staff identity, capability checks, OTP replay protection, session
binding and expiry. The browser builds navigation from the server's capability
snapshot and treats the response of each operation as authoritative. The staff
transport permits the staff catalog, excludes role administration, refuses
redirects, avoids the browser cache and does not automatically retry staff calls.

Password, token and device inputs are cleared immediately after the form is
submitted. Staff access, data, and drafts exist only in memory. The isolated
query client and request abort scope are discarded on manual lock, grant expiry,
session change or departure. A rejected protected read removes access and its
private query data. A normal JWT rejection ends the invalid ordinary session.
Staff MFA expiry returns to the verification form. A rejected mutation can
reflect case-specific rules such as reviewer independence, so it never becomes
a success or a source of new permissions.

The browser omits intake actors from case history and renders evidence as text,
with no external links, previews or fetches. Copyright claimant fields are
rendered only under copyright review. The ordinary appeal response remains
unchanged. Audit metadata is rendered as escaped text. The browser never sends
staff data to the player or public routes.

Writes carry the displayed revision and require renewed review after conflicts.
The server owns case and appeal concurrency, final outcomes, overlap and
authorization. Retry-After blocks staff transport requests for the supplied
window. The production interface has no enrollment, recovery, role management,
legacy resolve, evidence upload or staff credential storage.
