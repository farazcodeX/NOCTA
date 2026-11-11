"""Stop only running writers, back up, then restore their prior running state."""

import argparse
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from nocta.config import load_local_env
from nocta.operations.backup import record_status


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
    ]
    running = subprocess.check_output(
        compose + ["ps", "--services", "--status", "running"], text=True
    ).splitlines()
    writers = [service for service in ["web", "worker"] if service in running]
    result = 1
    try:
        if writers:
            subprocess.run(
                compose + ["stop", *writers],
                check=True,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
        database = subprocess.check_output(compose + ["ps", "-q", "db"], text=True).strip()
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
    except (OSError, subprocess.SubprocessError, RuntimeError):
        print(
            "Coordinated backup failed; investigate protected configuration and source health.",
            file=sys.stderr,
        )
    finally:
        if writers:
            restart = subprocess.run(
                compose + ["start", *writers], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
            )
            if restart.returncode:
                result = 1
                print("Writer restart failed; manual incident response required.", file=sys.stderr)
    record_status(
        args.status_file, ok=result == 0, operation="backup", writer_restart_ok=result == 0
    )
    return result


if __name__ == "__main__":
    raise SystemExit(main())
