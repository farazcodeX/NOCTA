"""Real isolated role, encrypted backup and database/media restoration drill."""

import argparse
import hashlib
import json
import os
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


def child(phase, state):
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
    from tests.rights_helpers import declaration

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
        uploaded = c.post(
            path + "audio/",
            {
                "file": SimpleUploadedFile("tone.wav", tone.read_bytes()),
                "rights_declaration": json.dumps(declaration()),
            },
            format="multipart",
        )
        assert uploaded.status_code == 202, uploaded.data
        queued_before = ProcessingJob.objects.filter(state="queued").count()
        started = time.perf_counter()
        assert process_one()
        worker_seconds = round(time.perf_counter() - started, 4)
        asset = AudioAsset.objects.get(track_id=pk)
        assert asset.state == "ready"
        published = c.patch(path, {"status": "published"}, format="json")
        assert published.status_code == 200, published.data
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
                "processing_seconds": worker_seconds,
            },
        }
        state.write_text(json.dumps(data, default=str))
    else:
        expected = json.loads(state.read_text())
        assert User.objects.get(pk=expected["owner"]).biography == "Restored profile"
        asset = AudioAsset.objects.get(track_id=expected["track"])
        assert str(asset.active_version_id) == expected["version"]
        assert MediaVersion.objects.filter(pk=expected["version"]).exists()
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
    parser.add_argument(
        "--postgres-container", default=os.getenv("NOCTA_POSTGRES_CONTAINER", "nocta-db-1")
    )
    args = parser.parse_args()
    if args.phase:
        child(args.phase, args.state)
        return 0
    load_local_env(ROOT / ".env")
    suffix = uuid.uuid4().hex[:10]
    roles = {kind: "nocta_" + kind + "_" + suffix for kind in ["migration", "runtime", "backup"]}
    passwords = {role: secrets.token_urlsafe(32) for role in roles.values()}
    names = ["nocta_recovery_src_" + suffix, "nocta_recovery_dst_" + suffix]
    admin = dict(
        dbname=os.getenv("POSTGRES_DB", "nocta"),
        user=os.environ["POSTGRES_USER"],
        password=os.environ.get("POSTGRES_PASSWORD", ""),
        host=os.getenv("POSTGRES_HOST", "127.0.0.1"),
        port=os.getenv("POSTGRES_PORT", "5432"),
    )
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

            backup = create(
                root / "backups",
                media,
                container=args.postgres_container,
                recipient=cert,
                quiesced=True,
            )
            payload = root / "payload"
            payload.mkdir(mode=0o700)
            unpack(backup, payload, container=args.postgres_container, certificate=cert, key=key)
            os.environ.update(
                PGDATABASE=names[1],
                PGUSER=roles["migration"],
                PGPASSWORD=passwords[roles["migration"]],
            )
            restore_payload(
                payload, restored, container=args.postgres_container, confirmed_database=names[1]
            )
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
                ],
                env,
            )
            # Corrupted encrypted artifacts must fail before any target is touched.
            artifact = backup / "backup.cms"
            data = bytearray(artifact.read_bytes())
            data[-1] ^= 1
            artifact.write_bytes(data)
            corrupt = root / "corrupt"
            corrupt.mkdir()
            try:
                unpack(
                    backup, corrupt, container=args.postgres_container, certificate=cert, key=key
                )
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
                        "restored_sessions_revoked": True,
                        "corruption_rejected": True,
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
