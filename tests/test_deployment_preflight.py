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
            "AppArmorProfile": deployment_preflight.WORKER_PROFILE,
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

    def smoke(command, **kwargs):
        decoder_checks.append(command)
        return deployment_preflight.subprocess.CompletedProcess(command, 0)

    monkeypatch.setattr(
        deployment_preflight,
        "apparmor_status",
        lambda: dict.fromkeys(
            (deployment_preflight.WORKER_PROFILE, deployment_preflight.DECODER_PROFILE), "enforce"
        ),
    )
    monkeypatch.setattr(deployment_preflight.subprocess, "check_output", inspect)
    monkeypatch.setattr(deployment_preflight.subprocess, "run", smoke)

    assert deployment_preflight.main() == bool(expected)
    assert json.loads(capsys.readouterr().out)["failures"] == expected
    assert decoder_checks == [
        [
            "docker",
            "exec",
            "synthetic-worker",
            "python",
            "scripts/verify_decoder_runtime.py",
            "--require-apparmor",
        ]
    ]


@pytest.mark.parametrize(
    ("kernel", "profiles", "worker_status", "decoder_status"),
    [
        (None, None, "unavailable", "unavailable"),
        ("N", "", "unavailable", "unavailable"),
        ("Y", None, "unreadable", "unreadable"),
        ("Y", "nocta-media-worker-extra (enforce)", "missing", "missing"),
        (
            "Y",
            "nocta-media-worker (enforce)\nnocta-media-worker (complain)",
            "unreadable",
            "missing",
        ),
        ("Y", "docker-default (enforce)", "missing", "missing"),
        ("Y", "nocta-media-worker (enforce)", "enforce", "missing"),
        (
            "Y",
            "nocta-media-worker (enforce)\nnocta-media-decoder (complain)",
            "enforce",
            "complain",
        ),
        (
            "Y",
            "nocta-media-worker (complain)\nnocta-media-decoder (enforce)",
            "complain",
            "enforce",
        ),
        ("Y", "nocta-media-worker (enforce)\nnocta-media-decoder (enforce)", "enforce", "enforce"),
    ],
)
def test_apparmor_host_gate(
    tmp_path, monkeypatch, capsys, kernel, profiles, worker_status, decoder_status
):
    enabled = tmp_path / "enabled"
    loaded = tmp_path / "profiles"
    if kernel is not None:
        enabled.write_text(kernel)
    if profiles is not None:
        loaded.write_text(profiles)
    monkeypatch.setattr(deployment_preflight, "APPARMOR_ENABLED", enabled)
    monkeypatch.setattr(deployment_preflight, "APPARMOR_PROFILES", loaded)
    monkeypatch.setattr(sys, "argv", ["deployment_preflight.py", "--apparmor-only"])

    assert deployment_preflight.main() == int({worker_status, decoder_status} != {"enforce"})
    assert json.loads(capsys.readouterr().out) == {
        deployment_preflight.WORKER_PROFILE: worker_status,
        deployment_preflight.DECODER_PROFILE: decoder_status,
    }


@pytest.mark.parametrize("label", ["docker-default", "unconfined", "nocta-media-ci"])
def test_worker_gate_rejects_unexpected_attachment(monkeypatch, capsys, label):
    preflight = deployment_preflight
    inspection = [{"AppArmorProfile": label, "HostConfig": {}, "Config": {}}]
    bounds = dict.fromkeys(("cpu.max", "memory.max", "pids.max"), "unknown")
    outputs = iter([json.dumps(inspection), json.dumps(bounds)])
    monkeypatch.setattr(sys, "argv", ["deployment_preflight.py", "--worker", "worker"])
    monkeypatch.setattr(preflight.subprocess, "check_output", lambda *args, **kwargs: next(outputs))
    monkeypatch.setattr(
        preflight.subprocess, "run", lambda *args, **kwargs: pytest.fail("Decoder ran")
    )
    monkeypatch.setattr(
        preflight,
        "apparmor_status",
        lambda: dict.fromkeys((preflight.WORKER_PROFILE, preflight.DECODER_PROFILE), "enforce"),
    )

    assert preflight.main() == 1
    result = json.loads(capsys.readouterr().out)
    assert not result["apparmor_enforced"] and not result["decoder_preflight"]


def test_worker_gate_rejects_capability_add_and_failed_decoder_attestation(monkeypatch, capsys):
    preflight = deployment_preflight
    inspection = [
        {
            "AppArmorProfile": preflight.WORKER_PROFILE,
            "HostConfig": {
                "ReadonlyRootfs": True,
                "CapDrop": ["ALL"],
                "CapAdd": ["SYS_ADMIN"],
                "SecurityOpt": ["no-new-privileges:true", "seccomp=media.json"],
                "Memory": 805306368,
                "NanoCpus": 1000000000,
                "PidsLimit": 64,
            },
            "Config": {"User": "1000:1000"},
        }
    ]
    bounds = {"cpu.max": "100000 100000", "memory.max": "805306368", "pids.max": "64"}
    outputs = iter([json.dumps(inspection), json.dumps(bounds)])
    monkeypatch.setattr(sys, "argv", ["deployment_preflight.py", "--worker", "worker"])
    monkeypatch.setattr(preflight.subprocess, "check_output", lambda *args, **kwargs: next(outputs))
    monkeypatch.setattr(
        preflight.subprocess,
        "run",
        lambda command, **kwargs: preflight.subprocess.CompletedProcess(command, 126),
    )
    monkeypatch.setattr(
        preflight,
        "apparmor_status",
        lambda: dict.fromkeys((preflight.WORKER_PROFILE, preflight.DECODER_PROFILE), "enforce"),
    )

    assert preflight.main() == 1
    result = json.loads(capsys.readouterr().out)
    assert result["failures"] == ["cap_drop", "decoder_preflight_failed"]
    assert not result["apparmor_enforced"] and not result["decoder_preflight"]
