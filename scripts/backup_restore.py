"""Protected local control-plane backup/restore. See docs/BACKUP_AND_RESTORE.md."""

import argparse
import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from nocta.operations.backup import create, unpack, restore_payload, prune_backups, record_status


def main():
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("operation", choices=["backup", "verify", "restore"])
    parser.add_argument("--backup", required=True, type=Path)
    parser.add_argument("--media", type=Path)
    parser.add_argument("--postgres-container")
    parser.add_argument("--quiesced", action="store_true")
    parser.add_argument("--recipient-cert", type=Path)
    parser.add_argument("--recipient-key", type=Path)
    parser.add_argument("--plaintext-drill", action="store_true")
    parser.add_argument("--confirm-empty-database")
    parser.add_argument("--status-file", type=Path)
    parser.add_argument("--retain-count", type=int)
    parser.add_argument("--confirm-retention", action="store_true")
    args = parser.parse_args()
    ok = False
    try:
        if args.operation == "backup":
            if args.media is None:
                raise ValueError("Media root is required")
            result = create(
                args.backup,
                args.media,
                container=args.postgres_container,
                recipient=args.recipient_cert,
                plaintext_drill=args.plaintext_drill,
                quiesced=args.quiesced,
            )
            if args.retain_count is not None:
                prune_backups(args.backup, args.retain_count, confirmed=args.confirm_retention)
            print("Backup verified and completed:", result.name)
        else:
            with tempfile.TemporaryDirectory(prefix="nocta-restore-") as tmp:
                unpack(
                    args.backup,
                    Path(tmp),
                    container=args.postgres_container,
                    certificate=args.recipient_cert,
                    key=args.recipient_key,
                    plaintext_drill=args.plaintext_drill,
                )
                if args.operation == "restore":
                    if not args.media:
                        raise ValueError("Empty media target is required")
                    restore_payload(
                        Path(tmp),
                        args.media,
                        container=args.postgres_container,
                        confirmed_database=args.confirm_empty_database,
                    )
                print(
                    "Backup integrity verified."
                    if args.operation == "verify"
                    else "Isolated restore completed; verify application and media before routing traffic."
                )
        ok = True
    except Exception:
        print(
            "Backup/restore failed. Target must remain offline; inspect prerequisites and protected artifacts without logging secrets.",
            file=sys.stderr,
        )
    finally:
        if args.status_file:
            record_status(args.status_file, ok=ok, operation=args.operation)
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
