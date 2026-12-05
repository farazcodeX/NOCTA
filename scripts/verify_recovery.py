"""Real isolated role, encrypted backup and database/media restoration drill."""

import argparse
import hashlib
import json
import os
import re
import secrets
import subprocess
import sys
import tempfile
import time
import uuid
from pathlib import Path

import psycopg
from psycopg import sql

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from nocta.config import load_local_env
from nocta.operations.database import provision, check_runtime

ROOT = Path(__file__).resolve().parents[1]
LOOPBACK_HOSTS = {"127.0.0.1", "::1", "localhost"}


def local_database_host(host, port, stored_fixture):
    if host in LOOPBACK_HOSTS:
        return True
    return (
        stored_fixture
        and Path(host).is_absolute()
        and re.fullmatch(r"[0-9]{1,5}", port) is not None
        and (Path(host) / f".s.PGSQL.{port}").is_socket()
    )


def valid_child_environment(phase, state, environment, stored_fixture=False):
    suffix = "src" if phase == "seed" else "dst"
    return (
        state is not None
        and environment.get("DJANGO_SETTINGS_MODULE") == "nocta.settings.test"
        and local_database_host(
            environment.get("POSTGRES_HOST", ""),
            environment.get("POSTGRES_PORT", "5432"),
            stored_fixture,
        )
        and re.fullmatch(
            rf"nocta_recovery_{suffix}_[a-f0-9]{{10}}", environment.get("POSTGRES_DB", "")
        )
        is not None
    )


def activate_synthetic_fixture(tone):
    """Populate a completed recovery fixture without invoking the media decoder."""
    from apps.audio.models import MediaVersion
    from apps.audio.services import activate, claim_job
    from apps.audio.storage import storage

    job = claim_job()
    assert job is not None
    version = MediaVersion.objects.get(pk=job.version_id)
    # Encode a trusted, generated sine wave. No uploaded media is passed to this command.
    output = tone.with_suffix(".mp3")
    subprocess.run(
        [
            "ffmpeg",
            "-v",
            "error",
            "-nostdin",
            "-f",
            "lavfi",
            "-i",
            "sine=duration=1",
            "-b:a",
            "128k",
            "-y",
            str(output),
        ],
        check=True,
        capture_output=True,
    )
    store = storage()
    key = f"playback/{version.pk}-{job.lease_token}.mp3"
    size, checksum, _ = store.put_file(key, output)
    original = {
        "duration": 1.0,
        "codec": "pcm_s16le",
        "sample_rate": 44100,
        "channels": 1,
        "bitrate": 705600,
        "container": "wav",
        "bit_depth": 16,
    }
    rendition = {**original, "codec": "mp3", "container": "mp3", "bitrate": 128000}
    assert activate(job, original, key, [0.0, 0.12, 0.0], size, checksum, "encoded", rendition)


def inventory_media(root):
    files = {}
    for path in root.rglob("*"):
        if path.is_file():
            with path.open("rb") as stream:
                files[path.relative_to(root)] = (
                    path.stat().st_size,
                    hashlib.file_digest(stream, "sha256").hexdigest(),
                )
    return files


def child(phase, state, stored_fixture):
    import django

    django.setup()
    from django.conf import settings
    from django.contrib.auth import get_user_model
    from django.contrib.auth.models import Permission
    from django.core.files.uploadedfile import SimpleUploadedFile
    from apps.audio.services import process_one
    from apps.audio.models import AudioAsset, MediaVersion, ProcessingJob
    from apps.catalog.models import Track, Playlist
    from apps.accounts.models import AuthSession
    from apps.moderation.models import Evidence, AuditEvent
    from apps.moderation import services
    from rest_framework.test import APIClient

    User = get_user_model()
    password = os.environ["NOCTA_DRILL_PASSWORD"]
    if phase == "seed":
        owner = User.objects.create_user(
            username="restore-artist",
            email="restore-artist@example.test",
            password=password,
            verified=True,
            biography="Restored profile",
        )
        listener = User.objects.create_user(
            username="restore-listener",
            email="restore-listener@example.test",
            password=password,
            verified=True,
        )
        staff = User.objects.create_user(
            username="restore-staff",
            email="restore-staff@example.test",
            is_staff=True,
            is_superuser=True,
        )
        staff.user_permissions.set(Permission.objects.filter(content_type__app_label="moderation"))
        c = APIClient(HTTP_HOST="localhost")
        pair = c.post(
            "/api/v1/auth/login/", {"username": owner.username, "password": password}
        ).data
        c.credentials(HTTP_AUTHORIZATION="Bearer " + pair["access"])
        r = c.post("/api/v1/tracks/", {"title": "Restored music", "visibility": "public"})
        assert r.status_code == 201, r.data
        pk = r.data["id"]
        path = f"/api/v1/tracks/{pk}/"
        settings.MEDIA_ROOT.mkdir(mode=0o700, parents=True, exist_ok=True)
        tone = settings.MEDIA_ROOT.parent / "tone.wav"
        subprocess.run(
            ["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "sine=duration=1", "-y", str(tone)],
            check=True,
            capture_output=True,
        )
        assert (
            c.post(
                path + "audio/", {"file": SimpleUploadedFile("tone.wav", tone.read_bytes())}
            ).status_code
            == 202
        )
        queued_before = ProcessingJob.objects.filter(state="queued").count()
        started = time.perf_counter()
        if stored_fixture:
            activate_synthetic_fixture(tone)
        else:
            assert process_one()
        fixture_seconds = round(time.perf_counter() - started, 4)
        asset = AudioAsset.objects.get(track_id=pk)
        assert asset.state == "ready"
        assert c.patch(path, {"status": "published"}, format="json").status_code == 200
        playlist = c.post(
            "/api/v1/playlists/", {"title": "Restored list", "visibility": "public"}
        ).data
        result = c.post(
            f"/api/v1/playlists/{playlist['id']}/items/",
            {"track": pk, "revision": playlist["revision"]},
        )
        assert result.status_code in {200, 201}, result.data
        case = services.submit_report(
            listener,
            {
                "track": Track.objects.get(pk=pk),
                "reason": "abuse",
                "details": "Synthetic evidence hold",
            },
        ).case
        services.transition(
            staff,
            case.pk,
            {"revision": 0, "state": "investigating", "note": "Preserve across restore"},
        )
        data = {
            "track": pk,
            "playlist": playlist["id"],
            "owner": str(owner.pk),
            "version": str(asset.active_version_id),
            "waveform": asset.waveform,
            "sha256": hashlib.sha256(
                Path(settings.MEDIA_ROOT / asset.playback_key).read_bytes()
            ).hexdigest(),
            "evidence": list(Evidence.objects.filter(case=case).values_list("id", flat=True)),
            "audit_count": AuditEvent.objects.count(),
            "session_count": AuthSession.objects.count(),
            "worker_queue": {
                "before": queued_before,
                "after": ProcessingJob.objects.filter(state="queued").count(),
                "synthetic_audio_seconds": 1,
                "processing_seconds": None if stored_fixture else fixture_seconds,
            },
        }
        state.write_text(json.dumps(data, default=str))
    else:
        expected = json.loads(state.read_text())
        assert User.objects.get(pk=expected["owner"]).biography == "Restored profile"
        asset = AudioAsset.objects.get(track_id=expected["track"])
        assert str(asset.active_version_id) == expected["version"]
        assert MediaVersion.objects.filter(pk=expected["version"]).exists()
        restored_version = asset.active_version
        assert restored_version.track_id == asset.track_id
        from apps.audio.storage import storage

        store = storage(create=False)
        assert store.checksum(restored_version.original_key) == restored_version.sha256
        assert store.checksum(restored_version.playback_key) == restored_version.playback_sha256
        assert asset.waveform == expected["waveform"]
        assert list(
            Playlist.objects.get(pk=expected["playlist"])
            .items.order_by("position")
            .values_list("track_id", flat=True)
        ) == [uuid.UUID(expected["track"])]
        assert Evidence.objects.filter(pk__in=expected["evidence"]).count() == len(
            expected["evidence"]
        )
        assert AuditEvent.objects.count() == expected["audit_count"]
        assert AuthSession.objects.count() == expected["session_count"]
        from django.core.management import call_command

        call_command("invalidate_restored_sessions", actor="restore-staff", confirm=True)
        assert not AuthSession.objects.filter(revoked_at__isnull=True).exists()
        c = APIClient(HTTP_HOST="localhost")
        response = c.post(
            "/api/v1/auth/login/", {"username": "restore-artist", "password": password}
        )
        assert response.status_code == 200, response.data
        c.credentials(HTTP_AUTHORIZATION="Bearer " + response.data["access"])
        response = c.get(f"/api/v1/tracks/{expected['track']}/stream/")
        assert response.status_code == 200, (
            response.data if hasattr(response, "data") else response.status_code
        )
        content = b"".join(response.streaming_content)
        assert hashlib.sha256(content).hexdigest() == expected["sha256"]
        assert (
            c.get(f"/api/v1/tracks/{expected['track']}/waveform/").data["peaks"]
            == expected["waveform"]
        )
        from django.db import connection, transaction, DatabaseError

        for statement in [
            "CREATE TABLE public.forbidden_runtime(id int)",
            "TRUNCATE moderation_auditevent",
            "ALTER TABLE moderation_auditevent DISABLE TRIGGER ALL",
            "UPDATE moderation_auditevent SET event=event",
            "DELETE FROM moderation_auditevent",
        ]:
            try:
                with transaction.atomic():
                    with connection.cursor() as cursor:
                        cursor.execute(statement)
            except DatabaseError:
                pass
            else:
                raise AssertionError("Runtime unexpectedly allowed a privileged operation")
        print(
            "PASS restricted runtime: restored account/catalog/playlist/session policy/media/waveform/evidence/audit and privilege denials"
        )


def run_child(args, env):
    result = subprocess.run(args, env=env, cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if result.returncode:
        # Drills contain synthetic inputs, but never dump process configuration or credentials.
        sys.stderr.write("Recovery drill subprocess failed: " + args[1].split("/")[-1] + "\n")
        diagnostic = Path(os.getenv("NOCTA_DRILL_DIAGNOSTIC", "/tmp/nocta-recovery-child.log"))
        diagnostic.write_bytes(result.stderr)
        diagnostic.chmod(0o600)
        raise RuntimeError("Recovery drill failed")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--phase", choices=["seed", "verify"])
    parser.add_argument("--state", type=Path)
    parser.add_argument("--postgres-container")
    parser.add_argument(
        "--stored-fixture",
        action="store_true",
        help="Use trusted synthetic stored media for recovery-only verification without the decoder.",
    )
    args = parser.parse_args()
    if args.phase:
        if not valid_child_environment(args.phase, args.state, os.environ, args.stored_fixture):
            parser.error(
                "Recovery phases require test settings and a generated local recovery database"
            )
        child(args.phase, args.state, args.stored_fixture)
        return 0
    load_local_env(ROOT / ".env")
    host = os.getenv("POSTGRES_HOST", "127.0.0.1")
    if args.stored_fixture and not args.postgres_container:
        parser.error("--stored-fixture requires an explicit disposable PostgreSQL container")
    port = os.getenv("POSTGRES_PORT", "5432")
    if not local_database_host(host, port, args.stored_fixture):
        parser.error(
            "Use disposable PostgreSQL on loopback or a local socket with --stored-fixture"
        )
    suffix = uuid.uuid4().hex[:10]
    roles = {kind: "nocta_" + kind + "_" + suffix for kind in ["migration", "runtime", "backup"]}
    passwords = {role: secrets.token_urlsafe(32) for role in roles.values()}
    names = ["nocta_recovery_src_" + suffix, "nocta_recovery_dst_" + suffix]
    admin = dict(
        dbname=os.getenv("POSTGRES_DB", "nocta"),
        user=os.environ["POSTGRES_USER"],
        password=os.environ.get("POSTGRES_PASSWORD", ""),
        host=host,
        port=port,
    )
    container = args.postgres_container or os.getenv("NOCTA_POSTGRES_CONTAINER", "nocta-db-1")
    connection = psycopg.connect(**admin, autocommit=True)
    old_env = os.environ.copy()
    (ROOT / "var").mkdir(exist_ok=True)
    try:
        for role, password in passwords.items():
            connection.execute(
                sql.SQL(
                    "CREATE ROLE {} LOGIN PASSWORD {} NOSUPERUSER NOCREATEDB NOCREATEROLE"
                ).format(sql.Identifier(role), sql.Literal(password))
            )
        for name in names:
            connection.execute(
                sql.SQL("CREATE DATABASE {} OWNER {}").format(
                    sql.Identifier(name), sql.Identifier(roles["migration"])
                )
            )
        with tempfile.TemporaryDirectory(prefix="recovery-", dir=ROOT / "var") as tmp:
            root = Path(tmp)
            media = root / "source-media"
            restored = root / "restored-media"
            state = root / "state.json"
            env = os.environ.copy()
            env.update(
                DJANGO_SETTINGS_MODULE="nocta.settings.test",
                POSTGRES_HOST=admin["host"],
                POSTGRES_PORT=admin["port"],
                POSTGRES_DB=names[0],
                POSTGRES_USER=roles["migration"],
                POSTGRES_PASSWORD=passwords[roles["migration"]],
                NOCTA_MEDIA_ROOT=str(media),
                NOCTA_DRILL_PASSWORD=secrets.token_urlsafe(32),
            )
            run_child([sys.executable, "manage.py", "migrate", "--noinput"], env)
            with psycopg.connect(**{**admin, "dbname": names[0]}) as source:
                provision(
                    source,
                    database=names[0],
                    migration=roles["migration"],
                    runtime=roles["runtime"],
                    backup=roles["backup"],
                )
            env.update(
                POSTGRES_USER=roles["runtime"], POSTGRES_PASSWORD=passwords[roles["runtime"]]
            )
            with psycopg.connect(
                **{
                    **admin,
                    "dbname": names[0],
                    "user": roles["runtime"],
                    "password": passwords[roles["runtime"]],
                }
            ) as runtime:
                check_runtime(runtime)
            run_child(
                [
                    sys.executable,
                    str(Path(__file__).resolve()),
                    "--phase",
                    "seed",
                    "--state",
                    str(state),
                    *(["--stored-fixture"] if args.stored_fixture else []),
                ],
                env,
            )
            # OpenSSL CMS GCM encryption is exercised, not a placeholder backup.
            cert = root / "recipient.pem"
            key = root / "recipient.key"
            subprocess.run(
                [
                    "openssl",
                    "req",
                    "-x509",
                    "-newkey",
                    "rsa:2048",
                    "-nodes",
                    "-days",
                    "1",
                    "-subj",
                    "/CN=NOCTA recovery drill",
                    "-keyout",
                    str(key),
                    "-out",
                    str(cert),
                ],
                check=True,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            os.chmod(key, 0o600)
            os.environ.update(
                PGHOST=admin["host"],
                PGPORT=str(admin["port"]),
                PGDATABASE=names[0],
                PGUSER=roles["backup"],
                PGPASSWORD=passwords[roles["backup"]],
            )
            with psycopg.connect(
                **{
                    **admin,
                    "dbname": names[0],
                    "user": roles["backup"],
                    "password": passwords[roles["backup"]],
                }
            ) as readonly:
                for statement in [
                    "UPDATE accounts_user SET is_active=false",
                    "SELECT nextval('django_migrations_id_seq')",
                ]:
                    try:
                        with readonly.transaction():
                            readonly.execute(statement)
                    except psycopg.errors.InsufficientPrivilege:
                        pass
                    else:
                        raise AssertionError("Backup role unexpectedly allowed a source mutation")
            from nocta.operations.backup import create, unpack, restore_payload

            with psycopg.connect(
                **{
                    **admin,
                    "dbname": names[0],
                    "user": roles["runtime"],
                    "password": passwords[roles["runtime"]],
                }
            ):
                try:
                    create(
                        root / "backups",
                        media,
                        container=container,
                        recipient=cert,
                        quiesced=True,
                    )
                except ValueError as error:
                    assert str(error).startswith("Other database clients are connected")
                else:
                    raise AssertionError("Backup accepted a connected runtime client")
            assert not (root / "backups").exists()

            source_inventory = inventory_media(media)
            started = time.perf_counter()
            backup = create(
                root / "backups",
                media,
                container=container,
                recipient=cert,
                quiesced=True,
            )
            backup_seconds = round(time.perf_counter() - started, 4)
            payload = root / "payload"
            payload.mkdir(mode=0o700)
            started = time.perf_counter()
            metadata = unpack(backup, payload, container=container, certificate=cert, key=key)
            os.environ.update(
                PGDATABASE=names[1],
                PGUSER=roles["migration"],
                PGPASSWORD=passwords[roles["migration"]],
            )
            restore_payload(payload, restored, container=container, confirmed_database=names[1])
            restore_seconds = round(time.perf_counter() - started, 4)
            assert inventory_media(restored) == source_inventory
            assert metadata["media"] == {
                "files": len(source_inventory),
                "bytes": sum(size for size, _ in source_inventory.values()),
            }
            with psycopg.connect(**{**admin, "dbname": names[1]}) as target:
                provision(
                    target,
                    database=names[1],
                    migration=roles["migration"],
                    runtime=roles["runtime"],
                    backup=roles["backup"],
                )
            env.update(POSTGRES_DB=names[1], NOCTA_MEDIA_ROOT=str(restored))
            run_child(
                [
                    sys.executable,
                    str(Path(__file__).resolve()),
                    "--phase",
                    "verify",
                    "--state",
                    str(state),
                    *(["--stored-fixture"] if args.stored_fixture else []),
                ],
                env,
            )
            # Corrupted encrypted artifacts must fail before any target is touched.
            artifact = backup / "backup.cms"
            missing = root / "missing"
            missing.mkdir()
            artifact.rename(missing / artifact.name)
            try:
                unpack(backup, payload, container=container, certificate=cert, key=key)
            except FileNotFoundError:
                pass
            else:
                raise AssertionError("Missing backup artifact accepted")
            (missing / artifact.name).rename(artifact)
            encrypted_bytes = artifact.stat().st_size
            data = bytearray(artifact.read_bytes())
            data[-1] ^= 1
            artifact.write_bytes(data)
            corrupt = root / "corrupt"
            corrupt.mkdir()
            try:
                unpack(backup, corrupt, container=container, certificate=cert, key=key)
            except ValueError:
                pass
            else:
                raise AssertionError("Corrupt backup accepted")
            print(
                json.dumps(
                    {
                        "encrypted_backup": True,
                        "restored_database_and_media": True,
                        "runtime_privilege_denials": True,
                        "backup_write_denials": True,
                        "connected_runtime_client_rejected": True,
                        "restored_sessions_revoked": True,
                        "corruption_rejected": True,
                        "missing_artifact_rejected": True,
                        "fixture": "stored_synthetic"
                        if args.stored_fixture
                        else "sandboxed_worker",
                        "media_checksums_match": True,
                        "media": metadata["media"],
                        "database_dump_bytes": metadata["database_bytes"],
                        "encrypted_artifact_bytes": encrypted_bytes,
                        "postgresql_version_num": metadata["source_postgresql_version_num"],
                        "backup_seconds": backup_seconds,
                        "restore_seconds": restore_seconds,
                        "source_and_target": "isolated disposable PostgreSQL databases",
                        "worker_queue": json.loads(state.read_text())["worker_queue"],
                    },
                    sort_keys=True,
                )
            )
    finally:
        os.environ.clear()
        os.environ.update(old_env)
        for name in names:
            connection.execute(
                sql.SQL("DROP DATABASE IF EXISTS {} WITH (FORCE)").format(sql.Identifier(name))
            )
        for role in reversed(list(roles.values())):
            connection.execute(sql.SQL("DROP ROLE IF EXISTS {}").format(sql.Identifier(role)))
        connection.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
