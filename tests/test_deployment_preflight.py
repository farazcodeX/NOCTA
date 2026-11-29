import json
import sys

import pytest

from scripts import deployment_preflight


@pytest.mark.parametrize(
    ("requested_pids", "effective_pids", "effective_cpu", "effective_memory", "expected"),
    [
        (64, "64", "100000 100000", "805306368", []),
        (64, "48", "50000 100000", "536870912", []),
        (64, "max", "100000 100000", "805306368", ["enforced_cgroup_bounds"]),
        (64, "unknown", "100000 100000", "805306368", ["enforced_cgroup_bounds"]),
        (64, "128", "100000 100000", "805306368", ["enforced_cgroup_bounds"]),
        (64, "64", "100000 0", "805306368", ["enforced_cgroup_bounds"]),
        (64, "64", "400000 100000", "34359738368", ["enforced_cgroup_bounds"]),
        (
            None,
            "64",
            "100000 100000",
            "805306368",
            [
                "configured_resource_bounds",
                "enforced_cgroup_bounds",
            ],
        ),
    ],
)
def test_reports_failed_runtime_resource_limits(
    monkeypatch, capsys, requested_pids, effective_pids, effective_cpu, effective_memory, expected
):
    monkeypatch.setattr(sys, "argv", ["deployment_preflight.py", "--worker", "synthetic-worker"])
    inspection = [
        {
            "HostConfig": {
                "ReadonlyRootfs": True,
                "CapDrop": ["ALL"],
                "SecurityOpt": ["no-new-privileges:true", "seccomp=media.json"],
                "Memory": 805306368,
                "NanoCpus": 1000000000,
                "PidsLimit": requested_pids,
            },
            "Config": {"User": "1000:1000"},
            "AppArmorProfile": "nocta-media-ci",
        }
    ]
    cgroups = {
        "memory.max": effective_memory,
        "cpu.max": effective_cpu,
        "pids.max": effective_pids,
    }
    decoder_checks = []

    def inspect(command, *, text):
        assert text
        if command == ["docker", "inspect", "synthetic-worker"]:
            return json.dumps(inspection)
        assert command[:5] == ["docker", "exec", "synthetic-worker", "python", "-c"]
        assert "pids.max" in command[5]
        return json.dumps(cgroups)

    def smoke(command, *, check, **kwargs):
        assert check
        decoder_checks.append(command)

    monkeypatch.setattr(deployment_preflight.subprocess, "check_output", inspect)
    monkeypatch.setattr(deployment_preflight.subprocess, "run", smoke)

    assert deployment_preflight.main() == bool(expected)
    assert json.loads(capsys.readouterr().out)["failures"] == expected
    assert decoder_checks == [
        ["docker", "exec", "synthetic-worker", "python", "scripts/verify_decoder_runtime.py"]
    ]
