"""Inspect the deployed worker and exercise its real decoder isolation."""

import argparse
import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from nocta.worker_isolation import DECODER_PROFILE, WORKER_PROFILE

APPARMOR_ENABLED = Path("/sys/module/apparmor/parameters/enabled")
APPARMOR_PROFILES = Path("/sys/kernel/security/apparmor/profiles")


def apparmor_status():
    required = (WORKER_PROFILE, DECODER_PROFILE)
    try:
        enabled = APPARMOR_ENABLED.read_text().strip()
    except FileNotFoundError:
        return dict.fromkeys(required, "unavailable")
    except (OSError, UnicodeError):
        return dict.fromkeys(required, "unreadable")
    if enabled == "N":
        return dict.fromkeys(required, "unavailable")
    if enabled != "Y":
        return dict.fromkeys(required, "unreadable")
    try:
        entries = APPARMOR_PROFILES.read_text().splitlines()
    except (OSError, UnicodeError):
        return dict.fromkeys(required, "unreadable")

    states = {}
    for profile in required:
        modes = [
            line.removeprefix(profile + " ") for line in entries if line.startswith(profile + " ")
        ]
        if not modes:
            states[profile] = "missing"
        elif len(modes) == 1 and modes[0] in {"(enforce)", "(complain)"}:
            states[profile] = modes[0][1:-1]
        else:
            states[profile] = "unreadable"
    return states


READ_CGROUP_LIMITS = """
import json
from pathlib import Path

root = Path("/sys/fs/cgroup")
files = (root / name for name in ("memory.max", "cpu.max", "pids.max"))
print(json.dumps({file.name: file.read_text().strip() if file.is_file() else "unknown"
                  for file in files}))
"""


def within_cgroup_bounds(host, cgroups):
    memory = cgroups["memory.max"]
    pids = cgroups["pids.max"]
    cpu = cgroups["cpu.max"].split()
    if (
        not memory.isdecimal()
        or not pids.isdecimal()
        or len(cpu) != 2
        or not all(value.isdecimal() for value in cpu)
    ):
        return False
    quota, period = map(int, cpu)
    return (
        0 < int(memory) <= (host.get("Memory") or 0)
        and 0 < int(pids) <= (host.get("PidsLimit") or 0)
        and quota > 0
        and period > 0
        and quota * 1_000_000_000 <= period * (host.get("NanoCpus") or 0)
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    target = parser.add_mutually_exclusive_group(required=True)
    target.add_argument("--worker")
    target.add_argument("--apparmor-only", action="store_true")
    args = parser.parse_args()
    profiles = apparmor_status()
    profiles_enforcing = all(mode == "enforce" for mode in profiles.values())
    if args.apparmor_only:
        print(json.dumps(profiles, sort_keys=True))
        return 0 if profiles_enforcing else 1
    try:
        inspection = json.loads(
            subprocess.check_output(["docker", "inspect", args.worker], text=True)
        )[0]
        host = inspection["HostConfig"]
        config = inspection["Config"]
        security = host.get("SecurityOpt") or []
        failures = []
        if config.get("User") not in {"1000", "1000:1000"}:
            failures.append("nonroot_uid")
        if host.get("Privileged") or not host.get("ReadonlyRootfs"):
            failures.append("container_isolation")
        if "ALL" not in (host.get("CapDrop") or []) or host.get("CapAdd"):
            failures.append("cap_drop")
        if not any("no-new-privileges" in s for s in security):
            failures.append("no_new_privileges")
        if not any(
            s.startswith(("seccomp=", "seccomp:")) and "unconfined" not in s for s in security
        ):
            failures.append("scoped_seccomp")
        if any((host.get(key) or 0) <= 0 for key in ("Memory", "NanoCpus", "PidsLimit")):
            failures.append("configured_resource_bounds")
        cgroups = json.loads(
            subprocess.check_output(
                [
                    "docker",
                    "exec",
                    args.worker,
                    "python",
                    "-c",
                    READ_CGROUP_LIMITS,
                ],
                text=True,
            )
        )
        if not within_cgroup_bounds(host, cgroups):
            failures.append("enforced_cgroup_bounds")
        mac = inspection.get("AppArmorProfile", "")
        apparmor_attached = profiles_enforcing and mac == WORKER_PROFILE
        if not apparmor_attached:
            failures.append("apparmor_not_enforced")
        decoder_preflight = False
        if apparmor_attached:
            decoder_preflight = (
                subprocess.run(
                    [
                        "docker",
                        "exec",
                        args.worker,
                        "python",
                        "scripts/verify_decoder_runtime.py",
                        "--require-apparmor",
                    ],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.PIPE,
                ).returncode
                == 0
            )
            if not decoder_preflight:
                failures.append("decoder_preflight_failed")
        print(
            json.dumps(
                {
                    "decoder_preflight": decoder_preflight,
                    "apparmor_enforced": apparmor_attached and decoder_preflight,
                    "apparmor_profiles": profiles,
                    "cgroups": cgroups,
                    "failures": failures,
                },
                sort_keys=True,
            )
        )
        return 1 if failures else 0
    except Exception:
        print("Deployment preflight failed; no isolation guarantee established.", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
