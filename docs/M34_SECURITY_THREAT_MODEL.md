# M34 focused security threat model

The application trusts PostgreSQL, the release image and the host operator. Request
metadata and uploaded media are untrusted. The Django worker needs the database
and private media mount. FFmpeg and FFprobe decode job-local files and have no
operational need for the database, application secrets or network. Bubblewrap
isolates namespaces and binds the input read-only. The dedicated AppArmor layer
restricts the executable, filesystem and network separately from the worker.

| Priority | Component and path | Impact and evidence | Disposition |
| --- | --- | --- | --- |
| P1 | Production worker AppArmor and deployment gate | A nonempty Docker profile label, including a default profile or a label present in complain mode, previously satisfied the gate. The documented overlay was optional. Inadequate confinement would increase the impact of a compromised decoder. | Base Compose requires the worker label, preflight requires both profiles in enforce, and worker and launcher verify their live labels. Kernel enforcement and the complete transition remain a release blocker. |
| P1 | Boundary between decoder and private storage | The worker reused output paths for a probe and publication without verifying that they represented ordinary single-link files. A compromised decoder controls its workspace. This could cross the trust boundary back into the worker. No decoder compromise was reproduced. | Reject unsafe output before reuse and verify the opened publication descriptor. Cover rejection with a harmless fixture through the real job lifecycle. |
| P2 | Parent worker mount preparation and decoder compatibility | The worker needs Bubblewrap namespace setup and access to the configured media and DB. A target kernel or distribution may resolve aliased paths differently or lack stacking/network mediation. | Preserve seccomp, no-new-privileges, dropped outer capabilities, read-only root and backend-only Docker network. Validate effective policy on an approved host before release. |
| P2 | FFmpeg and dependency advisory review | Exact installed packages and representative target patch posture need verified advisory data. A successful smoke does not establish patch coverage. | No advisory scanner/database was available locally. Verify the actual proposed artifact in the approved release process. |
| Informational | Authorization, playback and upload | Track visibility and owner checks sit before streaming. Ticket auth resolves and rechecks live session and track access. Nginx uses internal locations. Upload filenames never become storage keys, and input validation uses size, checksum, file signatures and actual format inspection. | Focused PostgreSQL regressions preserved ownership, path safety, renewal, ranges and the M30.7 lock order. No substantiated authorization bypass was identified in this focused review. |
| Informational | Secrets and ingress | The worker requires private settings, while the decoder subprocess has a reduced environment. Production does not inherit debug, requires explicit host and secret settings, trusts forwarded scheme only on opt-in, and Nginx replaces forwarded headers. Logging omits request contents, tokens, raw errors and private paths. | Retain configuration and private logging tests. Target ingress and host evidence remain separate. |

No P0 finding was confirmed. Static source review covers architecture and policy
intent. It does not establish denials on a running kernel.
