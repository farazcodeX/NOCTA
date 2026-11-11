# Milestone 7 threat assessment

| Threat | Existing protection | M7 protection | Remaining assumption |
|---|---|---|---|
| Stolen/replayed JWT | Stateful sessions, token version/password binding, refresh rotation | Suspension revokes sessions; restricted appeal tokens fail ordinary auth | HTTPS, strong signing keys and password security |
| Privileged password compromise | Django staff/admin permissions | OTP admin and session-bound API step-up; replay rejection | Enrollment ceremony, OTP database/backups, short step-up window |
| Moderator overreach/IDOR | Ownership checks, private profiles | Explicit permissions, revisioned cases, independent appeals | Staff training; DB/shell owner is trusted |
| False copyright allegation | Existing reports | Separate intake and reviewer acceptance; confirmed independent enforcement | Legal review of fields, wording, response deadlines |
| Stale playback capability | Session-bound short-lived signed tickets | Fresh current restriction check for every stream/Range/waveform/ticket | In-flight/delivered bytes cannot be recalled |
| Hidden content leaks | Shared catalog/public policies | Live exclusions in discovery, social, notifications, artwork, owner reads | Measure query costs under real load |
| Malicious decoder/file | Signatures, bounded quotas, private keys, Bubblewrap/seccomp | Restrictions checked on upload and activation; no weakened sandbox | Patched FFmpeg/kernel and production AppArmor |
| Evidence destruction | Retained immutable media versions and cleanup | PROTECT references, held-version cleanup exclusion and deletion guard | Reviewed hold release/retention policy and disk monitoring |
| Audit rewriting | Historical action records | PostgreSQL append-only triggers and no mutation APIs | Runtime DB role must lack DDL/TRUNCATE privileges |
| Request abuse | Existing DRF account/media/social budgets | Intake/step-up budgets, duplicate constraints, case row locks | Approximate cache throttles do not defeat account farms |
| Secret/log leakage | Safe structured logs, generated request ID | No claimant contact or OTP/token auto-audit; private staff DTOs/no-store | Staff-entered notes must exclude secrets |
| Deployment misuse | Split production settings, restrictive CORS, CSRF, security headers, internal Nginx | Existing delivery configuration preserved and real HTTP restriction checks | TLS, proxy trust, backups, monitoring and incident response are operational |

Review included account reset/verification, JWT refresh/session revocation,
object ownership/credits/collaborators, private profiles, notification recipients,
quota/path/symlink checks, worker isolation, ticket/Range authorization, cache/error
headers and database role assumptions. Findings are covered by regression tests;
this is an implementation review, not independent penetration testing. No system
is production-certified by these checks.

Before deployment: legal policy and secure information-request transport, evidence
hold release/retention, MFA enrollment/recovery ceremony, restricted DB roles,
patching, AppArmor enforcement on the actual host, capacity/abuse monitoring,
security log retention and backups. These remain deployment requirements; no
Milestone 8 implementation or frontend is started.


## Final Milestone 8 integration

The final architecture, production/recovery/security status and external launch gates are
recorded in FINAL_MILESTONE_8_REPORT.md and PRODUCTION_RELEASE_CHECKLIST.md.
The generated FINAL_API_REFERENCE.md/openapi.json and REACT_INTEGRATION_GUIDE.md are the
current contract; earlier milestone reports remain historical evidence. M8 adds restricted
DB roles, encrypted recovery, offline MFA provisioning, private operations checks and
ordered moderation/audit indexes without replacing prior application functionality.
No React/frontend development is included.
