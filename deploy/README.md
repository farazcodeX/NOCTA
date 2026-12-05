# Media worker policy

`media-worker-seccomp.json` derives from Moby's default policy:
https://github.com/moby/profiles/blob/main/seccomp/default.json
retrieved 2026-11-09. Upstream Moby profiles are Apache-2.0 licensed:
https://github.com/moby/profiles/blob/main/LICENSE

It retains default-deny and the upstream syscall filters except permitting clone,
unshare, mount, umount2, pivot_root, setns and chroot for unprivileged Bubblewrap
namespaces. clone3 retains ENOSYS fallback. No host SYS_ADMIN capability is granted.
Keep non-root UID, cap-drop ALL and no-new-privileges; do not apply this profile to
an elevated container. Audit upstream policy updates as part of runtime maintenance.
The worker requires unprivileged user namespaces; validate actual FFprobe execution
on each deployment host. Decoder isolation fails closed when unsupported.

On Ubuntu 24.04 GitHub runners, Docker's default AppArmor profile independently
contains `deny mount`, so permitting syscalls in seccomp alone is insufficient.
CI loads `media-ci.apparmor` and selects it only for its decoder test container.
This profile derives from Moby v28.0.0's Apache-2.0 default template:
https://github.com/moby/moby/blob/v28.0.0/profiles/apparmor/template.go
It retains the default file/network/capability policy, proc/sys write denials,
signal and ptrace confinement, while allowing mount, pivot_root and userns for
Bubblewrap. These rules require the existing non-root UID, cap-drop ALL,
no-new-privileges, read-only root and scoped seccomp configuration. Namespace
capabilities do not grant host mount privileges. AppArmor remains enforced;
no unconfined profile, privileged container or host sysctl change is used.
Deployments with AppArmor must install/select an equivalent audited worker
profile and run the decoder smoke check. Compose does not automatically load
host policies or enable a profile on hosts without AppArmor.

## FFmpeg thread budgets

The decoder bounds input/probe codec threads and simple/complex filter pools to one.
Worker output codec threads remain explicitly one; the standalone runtime preflight
now applies the same output budget for both MP3 and PCM generation. Docker CPU quota
alone does not constrain the CPU count visible to FFmpeg's automatic thread pools.
These thread counts bound automatic pools, but FFmpeg also creates pipeline threads
independently of codec settings.

The decoder explicitly sets `RLIMIT_STACK` to 8MiB before executing FFmpeg/FFprobe.
glibc uses the inherited soft stack limit at process startup to size new thread
stacks. With a 64MiB host/container default, even the bounded pipeline exhausts
the existing 512MiB address-space budget. A local container with
`--ulimit stack=67108864:67108864` reproduces the reported MP3 `pthread_create`
failure before this stack bound; the same smoke check passes after it. The
regression launches the full decoder preflight with an inherited 64MiB stack
limit, including MP3 encoding and PCM waveform output. The decoder address-space,
CPU, file-size and descriptor limits remain unchanged, as do namespace, AppArmor,
seccomp and capability protections.

The wide-CPU synthetic regression separately exercises real filtering with a
simulated 64-core CPU count. Local passes do not establish a successful remote
Actions run. The older Bubblewrap mount-denial log concerns host AppArmor policy;
the current workflow explicitly loads and selects `nocta-media-ci`. Keep that
profile and the fail-closed decoder preflight.

## Production AppArmor stack

The production Compose base now attaches `nocta-media-worker`. The CI policy
above remains scoped to its existing test configuration. Production Bubblewrap
starts a trusted launcher via a named, non-fallback stacked transition to
`nocta-media-worker//&nocta-media-decoder`. The restrictive layer remains in
force when the launcher executes FFmpeg or FFprobe. The private proc mount is
used to attest the process's own label. The decoder profile has no network,
mount or arbitrary executable permission. Install both policies and run the
approved-host checks before using the production worker. See the
[M34 host procedure](../docs/M34_SECURITY_HARDENING_REPORT.md#host-installation-and-verification).
