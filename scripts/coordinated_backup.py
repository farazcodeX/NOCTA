"""Stop only running writers, back up, then restore their prior running state."""

import argparse
import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from nocta.config import load_local_env
from nocta.operations.backup import record_status


WRITERS = ("web", "worker", "email-worker")
INACTIVE = {"absent", "created", "exited", "dead"}


def writer_states(compose):
    raw = subprocess.check_output(
        compose + ["ps", "--all", "--format", "json"], text=True, stderr=subprocess.DEVNULL
    )
    rows = (
        json.loads(raw)
        if raw.lstrip().startswith("[")
        else [json.loads(line) for line in raw.splitlines() if line.strip()]
    )
    states = {name: "absent" for name in WRITERS}
    for row in rows:
        name = row["Service"]
        if name in states:
            if states[name] != "absent":
                raise RuntimeError("Multiple containers for a single-host writer")
            state = row["State"]
            states[name] = (
                state if state in INACTIVE | {"running", "paused", "restarting"} else "unknown"
            )
    return states


def restart_writers(compose, writers, initial):
    try:
        result = subprocess.run(
            compose + ["start", *writers], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
        )
        final = writer_states(compose)
        restored = all(
            final[name] == "running" if state == "running" else final[name] in INACTIVE
            for name, state in initial.items()
        )
    except (OSError, subprocess.SubprocessError, ValueError, KeyError, RuntimeError):
        return False, {name: "unknown" for name in WRITERS}
    return result.returncode == 0 and restored, final


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compose-env", required=True, type=Path)
    parser.add_argument("--backup-env", required=True, type=Path)
    parser.add_argument("--media", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--recipient-cert", required=True, type=Path)
    parser.add_argument("--status-file", required=True, type=Path)
    parser.add_argument("--project", default="nocta-production")
    parser.add_argument("--confirm-maintenance", action="store_true")
    args = parser.parse_args()
    if not args.confirm_maintenance:
        parser.error("Backup requires an approved write-maintenance window")
    for path in [args.compose_env, args.backup_env]:
        if path.is_symlink() or path.stat().st_mode & 0o077:
            parser.error("Configuration files must be private and not symlinks")
    load_local_env(args.backup_env)
    root = Path(__file__).resolve().parents[1]
    compose = [
        "docker",
        "compose",
        "--env-file",
        str(args.compose_env),
        "-p",
        args.project,
        "-f",
        str(root / "deploy/compose.production.yaml"),
        "--profile",
        "email",
    ]
    writers = []
    initial = final = None
    stopped = False
    restart_ok = None
    result = 1
    try:
        initial = writer_states(compose)
        if any(state not in INACTIVE | {"running"} for state in initial.values()):
            raise RuntimeError("A writer is transitioning or paused")
        writers = [name for name, state in initial.items() if state == "running"]
        if writers:
            subprocess.run(
                compose + ["stop", *writers],
                check=True,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
        final = writer_states(compose)
        if any(state not in INACTIVE for state in final.values()):
            raise RuntimeError("Writer quiescence was not confirmed")
        stopped = True
        database = subprocess.check_output(
            compose + ["ps", "-q", "db"], text=True, stderr=subprocess.DEVNULL
        ).strip()
        if not database:
            raise RuntimeError("Database service is unavailable")
        result = subprocess.run(
            [
                sys.executable,
                str(root / "scripts/backup_restore.py"),
                "backup",
                "--backup",
                str(args.output),
                "--media",
                str(args.media),
                "--postgres-container",
                database,
                "--recipient-cert",
                str(args.recipient_cert),
                "--status-file",
                str(args.status_file),
                "--quiesced",
            ]
        ).returncode
    except (OSError, subprocess.SubprocessError, ValueError, KeyError, RuntimeError):
        print(
            "Coordinated backup failed; verify writer states and protected configuration.",
            file=sys.stderr,
        )
    finally:
        if writers:
            restart_ok, final = restart_writers(compose, writers, initial)
            if not restart_ok:
                result = 1
                details = ", ".join(f"{name}={final[name]}" for name in WRITERS)
                print(
                    f"Writer restart failed ({details}); restore only the previously running services.",
                    file=sys.stderr,
                )
        elif initial is not None:
            final = final or initial
            restart_ok = all(state in INACTIVE for state in initial.values())
        if not stopped:
            result = 1
            details = ", ".join(f"{name}={(final or {}).get(name, 'unknown')}" for name in WRITERS)
            print(
                f"Quiescence was not confirmed; no snapshot was started. "
                f"Final states: {details}. Resolve the writer state before retrying.",
                file=sys.stderr,
            )
    record_status(
        args.status_file,
        ok=result == 0,
        operation="backup",
        writer_restart_ok=restart_ok,
        writers_quiesced=stopped,
        writer_states_before=initial,
        writer_states_after=final,
    )
    return result


if __name__ == "__main__":
    raise SystemExit(main())
