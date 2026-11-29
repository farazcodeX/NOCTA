# M32-A runtime verification report

**BLOCKED — APPROVED HOST UNAVAILABLE**

The local Linux 6.18.57 Builder still reports Docker cgroup version 2 and driver `none`, with rootless and built-in seccomp in its security options. `findmnt -n -t cgroup2 -o TARGET,OPTIONS` reported a read-only mount. The local subtree-control listing was empty. The visible Builder values were `400000 100000`, `34359738368` and `max` for CPU, memory and PIDs. These are Builder observations, not worker measurements. The read-only discovery commands exited zero. No alternate approved environment was supplied or found in the task.

M31 observed the same ineffective bounds for a disposable worker-configured container, absent AppArmor and a direct Bubblewrap UID-map failure. M32 did not repeat those probes, change the host or relax strict preflight. Real process membership, effective resource controls, namespace mappings, profile attachment and completed processing remain unverified on a suitable host. The [acceptance checklist](M32_A_RUNTIME_VERIFICATION.md) defines the evidence needed to unblock the gate.
