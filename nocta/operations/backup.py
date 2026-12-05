"""Quiesced PostgreSQL/media backup with OpenSSL CMS authenticated encryption."""

import hashlib
import json
import os
import shutil
import subprocess
import tarfile
import tempfile
import uuid
from datetime import datetime, timezone
from pathlib import Path


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def client(tool, container=None, *, interactive=False):
    if not container:
        return [tool]
    return [
        "docker",
        "exec",
        *(["-i"] if interactive else []),
        *[
            item
            for key in [
                "PGUSER",
                "PGPASSWORD",
                "PGDATABASE",
                "PGHOST",
                "PGPORT",
                "PGSSLMODE",
                "PGSSLROOTCERT",
            ]
            if key in os.environ
            for item in ["--env", key]
        ],
        container,
        tool,
    ]


def run(command, **kwargs):
    # Never emit raw database/OpenSSL diagnostics, connection details or private keys.
    result = subprocess.run(command, stderr=subprocess.PIPE, check=False, **kwargs)
    if result.returncode:
        raise RuntimeError("Backup subprocess failed")
    return result


def safe_members(archive):
    for member in archive.getmembers():
        path = Path(member.name)
        if path.is_absolute() or ".." in path.parts or not (member.isfile() or member.isdir()):
            raise ValueError("Unsafe backup member")
    return archive.getmembers()


def media_root(path):
    path = Path(path)
    if path.is_symlink() or not path.is_dir():
        raise ValueError("Media source must be a real directory")
    return path.resolve(strict=True)


def media_totals(archive):
    files = [member for member in safe_members(archive) if member.isfile()]
    return {"files": len(files), "bytes": sum(member.size for member in files)}


def pack_media(root, destination):
    root = media_root(root)
    if Path(destination).resolve().is_relative_to(root):
        raise ValueError("Media archive must be outside its source")
    with tarfile.open(destination, "w") as archive:
        for path in sorted(root.rglob("*")):
            if path.is_symlink():
                raise ValueError("Media backup refuses symlinks")
            if path.is_file():
                archive.add(path, arcname=path.relative_to(root).as_posix(), recursive=False)
            elif not path.is_dir():
                raise ValueError("Media backup requires ordinary files/directories")


def verify_inner(root, container=None):
    manifest = json.loads((root / "manifest.json").read_text())
    if manifest.get("format") not in {1, 2}:
        raise ValueError("Unknown backup format")
    for name in ["database.dump", "media.tar"]:
        if manifest["sha256"].get(name) != digest(root / name):
            raise ValueError("Backup checksum mismatch")
    if manifest["format"] == 2 and (
        manifest["quiesced"] is not True
        or type(manifest["source_postgresql_version_num"]) is not int
        or manifest["source_postgresql_version_num"] < 10000
        or manifest["database_bytes"] != (root / "database.dump").stat().st_size
    ):
        raise ValueError("Backup database metadata mismatch")
    with tarfile.open(root / "media.tar") as archive:
        if manifest["format"] == 2:
            if manifest["media"] != media_totals(archive):
                raise ValueError("Backup media metadata mismatch")
        else:
            safe_members(archive)
    with (root / "database.dump").open("rb") as source:
        run(
            client("pg_restore", container, interactive=True) + ["--list"],
            stdin=source,
            stdout=subprocess.DEVNULL,
        )
    return manifest


def create(
    destination, media, *, container=None, recipient=None, plaintext_drill=False, quiesced=False
):
    if not quiesced:
        raise ValueError("Stop web/worker/maintenance writers and explicitly confirm quiescence")
    if not recipient and not plaintext_drill:
        raise ValueError("A recipient certificate is required outside isolated plaintext drills")
    media = media_root(media)
    destination = Path(destination)
    if destination.resolve().is_relative_to(media):
        raise ValueError("Backup destination must be outside its media source")
    if int(
        query(
            # PostgreSQL hides other roles' backend_type from the backup role.
            "SELECT count(*) FROM pg_stat_activity WHERE datname=current_database() "
            "AND pid<>pg_backend_pid() AND (backend_type IS NULL OR backend_type='client backend')",
            container,
        )
    ):
        raise ValueError("Other database clients are connected; quiescence is not established")
    destination.mkdir(mode=0o700, parents=True, exist_ok=True)
    if destination.is_symlink() or destination.stat().st_mode & 0o077:
        raise ValueError("Backup destination must be a private mode-0700 directory")
    identifier = (
        "nocta-backup-"
        + datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        + "-"
        + uuid.uuid4().hex[:8]
    )
    partial = destination / (identifier + ".partial")
    partial.mkdir(mode=0o700)
    try:
        with tempfile.TemporaryDirectory(prefix="payload-", dir=partial) as tmp:
            payload = Path(tmp)
            with (payload / "database.dump").open("wb") as output:
                run(
                    client("pg_dump", container) + ["--format=custom", "--no-owner", "--no-acl"],
                    stdout=output,
                )
            pack_media(media, payload / "media.tar")
            with tarfile.open(payload / "media.tar") as archive:
                totals = media_totals(archive)
            manifest = {
                "format": 2,
                "created_at": datetime.now(timezone.utc).isoformat(),
                "quiesced": True,
                "source_postgresql_version_num": int(query("SHOW server_version_num", container)),
                "database_bytes": (payload / "database.dump").stat().st_size,
                "media": totals,
                "sha256": {name: digest(payload / name) for name in ["database.dump", "media.tar"]},
                "configuration": "Keep secrets in the separately backed-up secret vault; restore requires matching release/configuration.",
            }
            (payload / "manifest.json").write_text(
                json.dumps(manifest, sort_keys=True, indent=2) + "\n"
            )
            verify_inner(payload, container)
            bundle = partial / "payload.tar"
            with tarfile.open(bundle, "w") as archive:
                for name in ["database.dump", "media.tar", "manifest.json"]:
                    archive.add(payload / name, arcname=name, recursive=False)
            if recipient:
                run(
                    [
                        "openssl",
                        "cms",
                        "-encrypt",
                        "-aes-256-gcm",
                        "-binary",
                        "-outform",
                        "DER",
                        "-in",
                        str(bundle),
                        "-out",
                        str(partial / "backup.cms"),
                        str(recipient),
                    ],
                    stdout=subprocess.DEVNULL,
                )
                bundle.unlink()
                artifact = partial / "backup.cms"
            else:
                artifact = bundle
            os.chmod(artifact, 0o600)
            (partial / "integrity.json").write_text(
                json.dumps(
                    {"format": 1, "artifact": artifact.name, "sha256": digest(artifact)},
                    sort_keys=True,
                )
                + "\n"
            )
            os.chmod(partial / "integrity.json", 0o600)
        final = destination / identifier
        partial.rename(final)
        return final
    except Exception:
        shutil.rmtree(partial)
        raise


def unpack(backup, output, *, container=None, certificate=None, key=None, plaintext_drill=False):
    backup = Path(backup)
    output = Path(output)
    integrity = json.loads((backup / "integrity.json").read_text())
    name = integrity["artifact"]
    if name not in {"backup.cms", "payload.tar"} or digest(backup / name) != integrity["sha256"]:
        raise ValueError("Backup artifact checksum mismatch")
    bundle = output / "payload.tar"
    if name == "backup.cms":
        if not certificate or not key:
            raise ValueError("Offline recipient certificate and private key are required")
        run(
            [
                "openssl",
                "cms",
                "-decrypt",
                "-binary",
                "-inform",
                "DER",
                "-in",
                str(backup / name),
                "-recip",
                str(certificate),
                "-inkey",
                str(key),
                "-out",
                str(bundle),
            ],
            stdout=subprocess.DEVNULL,
        )
    elif plaintext_drill:
        shutil.copyfile(backup / name, bundle)
    else:
        raise ValueError("Plaintext is allowed only in explicitly selected isolated drills")
    with tarfile.open(bundle) as archive:
        members = safe_members(archive)
        if {m.name for m in members} != {"database.dump", "media.tar", "manifest.json"}:
            raise ValueError("Unexpected backup payload")
        archive.extractall(output, filter="data")
    bundle.unlink()
    return verify_inner(output, container)


def restore_payload(payload, media, *, container=None, confirmed_database=None):
    if not confirmed_database or os.environ.get("PGDATABASE") != confirmed_database:
        raise ValueError("Explicit empty target database confirmation required")
    if int(query("SELECT count(*) FROM pg_tables WHERE schemaname='public'", container)):
        raise ValueError("Restore target database is not empty")
    media = Path(media)
    if media.is_symlink() or (media.exists() and any(media.iterdir())):
        raise ValueError("Restore target media must be empty")
    media.mkdir(mode=0o700, parents=True, exist_ok=True)
    # Validate everything before creating database objects or media files.
    verify_inner(Path(payload), container)
    with (Path(payload) / "database.dump").open("rb") as source:
        run(
            client("pg_restore", container, interactive=True)
            + [
                "--exit-on-error",
                "--no-owner",
                "--no-acl",
                "--single-transaction",
                "--dbname",
                confirmed_database,
            ],
            stdin=source,
            stdout=subprocess.DEVNULL,
        )
    try:
        with tarfile.open(Path(payload) / "media.tar") as archive:
            safe_members(archive)
            archive.extractall(media, filter="data")
    except Exception:
        # Database restore has committed: never pretend a partial media restore is usable.
        raise RuntimeError(
            "Media restore failed; keep the isolated target offline and rebuild it from the verified backup"
        ) from None


def query(statement, container=None):
    if container:
        return (
            run(
                client("psql", container)
                + ["-XAt", "--set", "ON_ERROR_STOP=1", "--command", statement],
                stdout=subprocess.PIPE,
            )
            .stdout.decode()
            .strip()
        )
    import psycopg

    with psycopg.connect() as conn:
        return conn.execute(statement).fetchone()[0]


def prune_backups(root, keep, *, confirmed=False):
    """Explicit operator-approved backup rotation; never releases evidence holds."""
    import re

    if not confirmed or keep < 2:
        raise ValueError("Approved retention and at least two complete backups required")
    root = Path(root)
    if root.is_symlink() or root.stat().st_mode & 0o077:
        raise ValueError("Private backup root required")
    backups = sorted(
        p
        for p in root.iterdir()
        if re.fullmatch(r"nocta-backup-[0-9]{8}T[0-9]{6}Z-[a-f0-9]{8}", p.name)
    )
    if len(backups) <= keep:
        return 0
    for path in backups:
        if path.is_symlink() or not path.is_dir():
            raise ValueError("Unsafe backup directory")
    latest = backups[-1]
    integrity = json.loads((latest / "integrity.json").read_text())
    if (
        integrity["artifact"] not in {"backup.cms", "payload.tar"}
        or digest(latest / integrity["artifact"]) != integrity["sha256"]
    ):
        raise ValueError("Refusing retention without a verified latest backup")
    old = backups[:-keep]
    for path in old:
        shutil.rmtree(path)
    return len(old)


def record_status(path, *, ok, operation, **detail):
    path = Path(path)
    if path.is_symlink():
        raise ValueError("Status destination must not be a symlink")
    fd, name = tempfile.mkstemp(prefix=".nocta-status-", dir=path.parent)
    try:
        with os.fdopen(fd, "w") as output:
            os.fchmod(output.fileno(), 0o600)
            json.dump(
                {
                    "ok": ok,
                    "operation": operation,
                    "time": datetime.now(timezone.utc).isoformat(),
                    **detail,
                },
                output,
            )
            output.flush()
            os.fsync(output.fileno())
        os.replace(name, path)
    finally:
        Path(name).unlink(missing_ok=True)
