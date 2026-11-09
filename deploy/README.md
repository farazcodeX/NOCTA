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
