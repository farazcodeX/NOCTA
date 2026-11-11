# Staff security

Django permissions, not is_staff alone, authorize new moderation operations.
Run manage.py setup_moderation_roles to install least-privilege groups. It assigns
no users. Moderator: review_cases/enforce_content. Copyright reviewer adds
review_copyright. Senior moderator adds enforce_accounts/review_appeals/copyright.
Auditor has read_audit only. Only an OTP-verified superuser assigns staff roles via
staff/roles/ or Admin. Staff cannot mutate User or Group privileges via ordinary
model permissions. StaffRoles replaces roles/direct permissions and revokes
sessions; no user-supplied superuser flag is accepted.

Dependency: django-otp (locked version in uv.lock), using its TOTPDevice verifier,
replay counter and throttling. No custom OTP cryptography. Staff API first requires
a normal live JWT session. Enrollment now uses the protected offline command in
STAFF_ONBOARDING.md; no API returns a provisioning URL or seed. POST staff/mfa/
with password, device and token only verifies/confirm an existing provisioned device.
Never log/forward a code. A
confirmed device prevents password-only re-enrollment. TOTP verification is required
per JWT session, cached for NOCTA_STAFF_MFA_SECONDS (default 300, max 600). Cache
loss fails closed; session/password/version revocation invalidates access. OTP
secrets remain in protected PostgreSQL storage: restrict database/backups and
apply encryption at rest. First enrollment assumes staff identity was independently
verified when the administrator granted staff access; do not provision unverified
staff accounts. Adopt an enrollment ceremony in deployment operations.

Django Admin uses OTPAdminSite and OTPMiddleware: password/session login without
a verified device is insufficient. Admin verification and API step-up are separate.
Recovery has no password-only public reset: after independent identity verification,
a separate active superuser/operator uses recover_staff_mfa --actor ADMIN --target
STAFF --reason REFERENCE --confirm. It audits, revokes sessions and removes devices;
staff must enroll again. Protect shell access and require two-person operational
review; a database/shell administrator remains a privileged trust boundary.

MFA enrollment/verification/failure/recovery and API/Admin role changes are audited.
Django OTP plugin admin is reachable only behind OTPAdminSite; deployment must
restrict permissions to its device models to administrators. No SMS provider,
custom recovery codes or unimplemented phishing-resistant passkey claim.

Raw TOTP device forms are disabled even in Admin: metadata inspection is limited
to superusers and seeds are omitted. All device mutations use the audited
offline provisioning, password/token verification or offline recovery command. Group edits are
administrator-only and audited. Existing staff/admin tests were strengthened with
actual django-otp verification/session state; their original assertions remain.
