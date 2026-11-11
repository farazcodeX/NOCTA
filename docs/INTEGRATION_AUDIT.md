# Final integration audit

Baseline: fe886862bf4a70ee261bc488f85c830df68145f4. Review spans accounts,
catalog/playlists, audio, discovery/playback, social, moderation and runtime code.
Prior milestone reports describe history; current tests/code determine readiness.

| Priority | Finding | Resolution / evidence target |
|---|---|---|
| P0 | Production runtime role can own schema and bypass audit guards | Dedicated migration/runtime/backup roles and real restricted-role drill |
| P0 | No coordinated DB/private-media backup or actual restore procedure | Quiesced encrypted backups, integrity checks, empty-target restore drill |
| P1 | Staff enrollment API returns TOTP provisioning URL | Offline mode-0600 provisioning, API verification only; enrollment/recovery tests |
| P1 | Production topology/log-safe Nginx only documented as fragments | Complete isolated Compose/TLS Nginx configs and controlled local TLS check |
| P1 | Browser CORS omits idempotency headers and exposed Range/request IDs | Explicit CORS allow/expose lists and real preflight regressions |
| P1 | Case key-changing locks can block related FK audit inserts; withdraw races closure | Non-key case locks, consistent case→report order, concurrent checks |
| P1 | Durable queue/storage/backup operational signals absent | Private management-command snapshots, configurable alerts and runbooks |
| P1 | CI lacks real Nginx and recovery drills | Mandatory CI steps plus local exact-command execution |
| P2 | API schema is generated transiently, frontend contract scattered | Reproducible validated schema export/check and integrated React guide |
| P2 | Native and image decoder distribution versions differ | Maintained Debian13 image, package manifests and all-format isolation checks |
| External | Public TLS/SMTP, host AppArmor/cgroup guarantees, legal retention/release | Explicit deployment/approval gates, no claim from local simulations |

Untouched baseline native: first422 passed/1 decoder-dependent Range failure;
repeat423 passed/0 failed/0 skipped in60.26s. Hardened423 passed in72.58s;
real Nginx passed. Bounded synthetic decoder encode diagnostic:30 iterations each
of WAV/FLAC/Ogg/Opus passed. This does not establish the cause of the transient
native failure. No tests or sandbox boundaries were weakened.

GitHub PR/Actions API access is Forbidden; remote results remain unverified.
Official ffmpeg.org and www.debian.org security pages are also policy-denied.
Use available signed distribution packages, record exact runtime versions, and
require a current external advisory review before release rather than certify
patch completeness from a version string. No frontend or new infrastructure tier.
