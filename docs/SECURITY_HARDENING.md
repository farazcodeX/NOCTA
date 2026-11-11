# Security hardening and release gates

Preserved: live JWT sessions/rotation/revocation, object ownership/privacy, PostgreSQL
constraints/locks, private storage, Range/ticket reauthorization, Bubblewrap without
fallback, time/address-space/file bounds, scoped worker seccomp, non-root/cap-drop/
no-new-privileges, copyright/enforcement permissions, independent appeal review,
OTP Admin/staff verification and append-only PostgreSQL audit guards.

M8 adds role separation and audit DML revocation, coordinated encrypted recovery,
post-restore API/admin/challenge invalidation, offline OTP provisioning, safe Nginx/
Gunicorn logs, browser CORS header contracts, opt-in HSTS and an explicit production
configuration/host preflight. No security certification or penetration test claim.

TLS: production file listens only HTTPS, overwrites forwarded client/scheme headers,
keeps upstream/DB ports internal, and exposes no private media directory. API/body
caps and private no-store remain. Stock Nginx error logs can embed full request
lines, so production disables raw error output and uses credential-free status/
latency/request-ID access JSON plus safe application logs. Gunicorn uses the same
safe formatter. Real local TLS tests assert ticket/access/refresh strings are not
in Nginx or upstream logs. External platform/load-balancer logs must be reviewed too.

FFmpeg: release image uses digest-pinned python3.12-slim-trixie and signed Debian
packages, aligning the distribution generation with native development. Exact
package/runtime versions are recorded in validation evidence. Python requirements
retain artifact hashes. Official ffmpeg.org/security.html and Debian security pages
were blocked by the managed network; the official GitHub mirror release/7.1/RELEASE and branch/tag refs were retrieved:
7.1.5 at branch f9db090b14c255a8f1c5f8f41a4c92b723228763, matching the tested Debian
7:7.1.5-0+deb13u1 package. Detailed advisory review remains a named release
prerequisite, not a claim inferred from matching version numbers. Do not disable
TLS/checksums or weaken namespaces for compatibility. Supported MP3/WAV/FLAC/AAC/
M4A/Ogg/Opus, MP3 output, metadata and waveform are tested with actual decoders.

`deployment_preflight.py` examines the actual worker and executes its decoder.
Effective CPU/memory cgroup values must be no looser than configured bounds; merely
seeing a finite parent cgroup is insufficient. AppArmor must be enforced on the
adopted host (or another approved MAC solution needs a separately implemented
preflight). The local managed host does not prove this production gate. Its
functional Docker tests still enforce the available read-only/capability/seccomp/
namespace boundaries. No privileged/unconfined workaround is supplied.

Protect admin shell, Docker socket, secret manager, backup recipient private key and
DB owner credentials. CI-only Docker-control harness is not a production service.
Do not mount the Docker socket into web/worker. No automatic evidence release,
jurisdiction-specific legal assertions or universal XSS/token-storage remedy exists.
