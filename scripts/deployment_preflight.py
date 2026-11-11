"""Inspect the deployed worker and exercise its real decoder isolation."""

import argparse
import json
import subprocess
import sys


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
        if host.get("Memory", 0) <= 0 or host.get("NanoCpus", 0) <= 0:
            failures.append("configured_resource_bounds")
        cgroups = json.loads(
            subprocess.check_output(
                [
                    "docker",
                    "exec",
                    args.worker,
                    "python",
                    "-c",
                    "import json,pathlib; p=pathlib.Path('/sys/fs/cgroup'); print(json.dumps({n:(p/n).read_text().strip() if (p/n).exists() else 'unknown' for n in ['memory.max','cpu.max']}))",
                ],
                text=True,
            )
        )
        memory = cgroups["memory.max"]
        cpu = cgroups["cpu.max"].split()
        resource_enforced = False
        if memory.isdigit() and len(cpu) == 2 and all(value.isdigit() for value in cpu):
            resource_enforced = (
                int(memory) <= host.get("Memory", 0)
                and int(cpu[0]) / int(cpu[1]) <= host.get("NanoCpus", 0) / 1_000_000_000
            )
        if not resource_enforced:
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
