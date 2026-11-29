"""Inspect the deployed worker and exercise its real decoder isolation."""

import argparse
import json
import subprocess
import sys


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
    parser.add_argument("--worker", required=True)
    parser.add_argument("--allow-no-apparmor-for-local-drill", action="store_true")
    args = parser.parse_args()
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
        if "ALL" not in (host.get("CapDrop") or []):
            failures.append("cap_drop")
        if not any("no-new-privileges" in s for s in security):
            failures.append("no_new_privileges")
        if not any("seccomp" in s and "unconfined" not in s for s in security):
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
        if not mac or mac == "unconfined":
            if not args.allow_no_apparmor_for_local_drill:
                failures.append("apparmor_not_enforced")
        subprocess.run(
            ["docker", "exec", args.worker, "python", "scripts/verify_decoder_runtime.py"],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
        )
        print(
            json.dumps(
                {
                    "decoder_preflight": True,
                    "apparmor_enforced": bool(mac and mac != "unconfined"),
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
