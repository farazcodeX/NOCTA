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
