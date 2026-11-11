# Staff onboarding and recovery ceremony

Prerequisites: verified real identity, approved responsibility, protected operator
shell, secure transfer channel and a separate recovery administrator. Log only an
approval/reference, never OTP seed/code or password. The ceremony is a human control;
software cannot establish identity from a reason string.

1. Offline on the intended instance, run Django createsuperuser interactively using
   secrets supplied through a secure channel. Create a second independently controlled
   recovery administrator. Neither can use Admin without OTP. Do not hardcode or print
   passwords. Setup moderation groups with setup_moderation_roles; initial creation
   does not silently grant ordinary users staff roles.
2. From the trusted control plane run:
   `python manage.py enroll_staff_mfa --actor ADMIN --target STAFF --output /secure/new-enrollment.txt --reason APPROVAL_REFERENCE --confirm`.
   Initial bootstrap may enroll the first administrator themselves under the approved
   offline ceremony; subsequent grants require independently verified staff identity.
   Only an active administrator and unenrolled active staff target qualify. Existing
   devices require separate-admin recovery, not password-only replacement.
3. The command exclusively creates a mode0600 file with the provisioning URI, never
   prints it, never overwrites an existing file/symlink and rolls back failure. Transfer
   the file directly through the approved secure channel into the authenticator.
   Do not paste its contents into chat, logs, tickets, screenshots or API requests.
   Remove the private enrollment file after verified transfer/confirmation according
   to the adopted secure handling policy; do not retain it as an unprotected recovery key.
4. Staff obtains a normal JWT through login, then POSTs staff/mfa/ with password,
   device identifier (from protected device metadata), and a current TOTP code. Only
   verification result is returned; API enrollment no longer returns a seed/URI.
   Device confirmation/replay protection uses django-otp. Verify a protected staff
   operation and OTPAdminSite login. Every new API session needs its own step-up.
5. Assign least-privilege groups via an already OTP-verified superuser. Auditors are
   read-only; normal staff cannot grant privileges. Review staff membership regularly.

Lost/compromised device: independently verify the person and get approval. A separate
active administrator runs recover_staff_mfa --actor ADMIN --target STAFF --reason
REFERENCE --confirm. It refuses self-recovery, audits, revokes sessions and deletes
devices. Re-enroll with the offline procedure and verify new tokens; old sessions
never return. If no independent administrator remains, follow a separately approved
break-glass host/DB recovery process; do not invent a public bypass or reuse a seed.
Store recovery ownership/contacts in the protected operations register, not Git.

Tests exercise actual provisioning file privacy/exclusivity, API no-seed behavior,
TOTP verification/replay, session-bound authorization and separate-admin recovery.
MFA secrets exist in PostgreSQL and encrypted backups: restrict DB/backup access and
use encryption at rest. TOTP is not a phishing-resistant passkey claim.

The enrollment file deliberately contains only the secret provisioning URI. Obtain
its non-secret device identifier through the same protected operator shell and
transfer the identifier to that staff member along with the secure enrollment process:

```sh
python manage.py shell -c "from django_otp.plugins.otp_totp.models import TOTPDevice; print(TOTPDevice.objects.get(user__username='STAFF').persistent_id)"
```

Replace STAFF with the known target username. This prints only the identifier
(e.g. otp_totp.totpdevice/1), never the key/config_url. It also works for the first
administrator before OTPAdminSite access is available. Do not inspect/print the
provisioning file to obtain this metadata. The verification tests use this same
persistent_id and the actual django-otp token verifier.
