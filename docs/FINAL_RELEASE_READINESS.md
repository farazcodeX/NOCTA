# NOCTA final release readiness

**NO-GO — Release approval remains blocked.**

## Completed milestones

| Milestone | Local branch and completed commit | Verification evidence |
| --- | --- | --- |
| M47 — Database Completion | `feat/m47-database-completion` · `e9d310d35b18deb15eec1ec9fa032c3f6e9db23a` | Fresh PostgreSQL bootstrap and migration upgrades passed. Tests verified media ownership constraints, atomic upload retry, quota and cleanup behavior, and playlist stale-order protection. The focused PostgreSQL group had 40 passes. The worker-independent suite had 622 passes and 31 deselections. [M47 report](M47_DATABASE_COMPLETION.md) |
| M48 — API Completion | `feat/m48-api-completion` · `8313959a87f552e14eeae6a4aafaa9b8cc939e18` | The runtime tests observed a successful response for all 140 API operations and a 401 without credentials for all 101 protected operations. The focused group had 179 passes. The worker-independent suite had 736 passes and 31 deselections. [M48 report](M48_API_COMPLETION.md) |
| M49 — Backend Finalization | `feat/m49-backend-finalization` · `50c9d738f15731a185d092de6025c7bb0c5e5b07` | Worker failure handling now persists job and quota transitions when output cleanup fails, and retention rechecks version eligibility under lock. The worker-independent suite had 738 passes, 31 deselections and zero failures. Seven Chromium tests passed against disposable Nginx HTTPS. [M49 report](M49_BACKEND_FINALIZATION.md) |

## Verified capabilities

- **PostgreSQL integrity and migrations.** Disposable PostgreSQL 17.12 passed fresh bootstrap, supported upgrade checks, and migration drift checks. The tests exercised ownership, media-version relationships, transactional retry, and quota release. [Database operations](DATABASE_OPERATIONS.md) · [M47 report](M47_DATABASE_COMPLETION.md)
- **API contract and authentication.** PostgreSQL-backed HTTP tests exercised successful requests across the v1 inventory and anonymous rejection across all protected operations. OpenAPI, the generated API reference, the client manifest, and Ruff checks passed locally. [API reference](FINAL_API_REFERENCE.md) · [M48 report](M48_API_COMPLETION.md)
- **Private HTTPS and prepared-media playback.** Disposable loopback Nginx staging verified full GET, exact byte ranges, HEAD, seeking, protected-path denial, and session-bound ticket revocation. A fresh WAV persisted through job creation, with a matching stored source digest. Playback evidence used prepared media. [M49 report](M49_BACKEND_FINALIZATION.md) · [Deployment guide](PRODUCTION_DEPLOYMENT.md)
- **Account email.** The Django SMTP backend delivered verification and password-reset messages to an authenticated local STARTTLS receiver. The tests covered one-time token use, retry after SMTP 451, and rejection of an untrusted certificate before delivery. [M49 report](M49_BACKEND_FINALIZATION.md)
- **Backup and recovery.** An encrypted drill restored the disposable PostgreSQL database and two synthetic media files. It verified media checksums, restored-session revocation, restricted role privileges, and rejection of missing or corrupted artifacts. [M49 report](M49_BACKEND_FINALIZATION.md)

## Remaining release blockers

1. **AppArmor enforcement.** The cloud host could not attest either required profile, `nocta-media-worker` or `nocta-media-decoder`. Verify enforcement and effective resource limits on the approved host. Preserve worker confinement and isolation throughout verification. [M49 report](M49_BACKEND_FINALIZATION.md) · [Deployment guide](PRODUCTION_DEPLOYMENT.md)
2. **Real audio processing and fresh-upload playback.** Both remain unverified. Complete the fresh-upload journey through the approved confined decoder to ready media and playback after AppArmor enforcement is verified. [M49 report](M49_BACKEND_FINALIZATION.md)
3. **Production SMTP.** The available evidence covers an authenticated local STARTTLS receiver. Production verification and password-reset delivery still require the approved provider, host and controlled inbox. [Production release checklist](PRODUCTION_RELEASE_CHECKLIST.md) · [M49 report](M49_BACKEND_FINALIZATION.md)

## Release decision

**NO-GO — Release approval remains blocked.** M47–M49 complete the current implementation scope. Their evidence comes from local PostgreSQL, disposable HTTPS staging, local SMTP, and a synthetic restore. Production approval requires the outstanding evidence from the approved environment. [M49 report](M49_BACKEND_FINALIZATION.md)

## Next actions

1. Obtain an approved AppArmor-capable host.
2. Verify and enforce both required profiles.
3. Execute real audio processing under the approved confinement.
4. Verify playback of freshly uploaded and processed audio.
5. Verify production SMTP delivery.
6. Reassess release approval after all evidence is available.

## Development freeze

Backend feature development is complete for the current scope. The remaining work is release-gate verification. No additional feature-development milestone is necessary. [Development roadmap](DEVELOPMENT_ROADMAP.md)
