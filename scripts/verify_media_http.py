"""Actual Nginx/worker HTTP integration. Requires bootstrap, Docker and Bubblewrap.

Uses disposable private files/accounts; does not reset the database or print tokens.
"""

import argparse
import ssl
import hashlib
import json
import os
import secrets
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def verify():
    from nocta.config import load_local_env

    load_local_env(ROOT / ".env")
    tls = os.environ.get("NOCTA_VERIFY_TLS") == "1"
    if tls:
        os.environ.update(
            DJANGO_SETTINGS_MODULE="nocta.settings.production",
            NOCTA_TRUST_PROXY="false",
            NOCTA_TRUSTED_PROXIES="",
        )
    else:
        os.environ.setdefault("DJANGO_SETTINGS_MODULE", "nocta.settings.development")
    (ROOT / "var").mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="media-http-", dir=ROOT / "var") as directory:
        root = Path(directory)
        media = root / "media"
        media.mkdir(mode=0o700)
        os.environ.update(
            NOCTA_MEDIA_ROOT=str(media), NOCTA_DELIVERY="nginx", NOCTA_PLAYBACK_TTL="5"
        )
        import django

        django.setup()
        from django.core.management import call_command

        call_command("migrate", interactive=False, verbosity=0)
        call_command("createcachetable", verbosity=0)
        from django.contrib.auth import get_user_model
        from apps.audio.models import AudioAsset

        User = get_user_model()
        name = "mediahttp" + uuid.uuid4().hex[:12]
        password = secrets.token_urlsafe(32)
        user = User.objects.create_user(
            username=name, email=name + "@example.com", password=password, verified=True
        )
        config = root / "nginx.conf"
        config.write_text("""
worker_processes 1;
pid /tmp/nocta.pid;
error_log /dev/stderr warn;
events { worker_connections 128; }
http {
 access_log off;
 client_body_temp_path /tmp/client;
 proxy_temp_path /tmp/proxy;
 fastcgi_temp_path /tmp/fastcgi;
 uwsgi_temp_path /tmp/uwsgi;
 scgi_temp_path /tmp/scgi;
 server { listen 8080; client_max_body_size 101m;
  location /api/ { proxy_pass http://unix:/verify/upstream.sock:; proxy_set_header Host $host; }
  location /_protected_head/ { internal; alias /srv/nocta/media/; max_ranges 0; add_header Cache-Control "private, no-store" always; }
  location /_protected/ { internal; alias /srv/nocta/media/; max_ranges 1; add_header Cache-Control "private, no-store" always; }
 }
}
""")
        extra_mounts = []
        context = None
        if tls:
            tls_dir = root / "tls"
            tls_dir.mkdir(mode=0o700)
            cert = tls_dir / "fullchain.pem"
            key = tls_dir / "privkey.pem"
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
                    "/CN=localhost",
                    "-addext",
                    "subjectAltName=IP:127.0.0.1,DNS:localhost",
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
            config.write_text((ROOT / "deploy/nginx.production.conf").read_text())
            upstream = root / "upstream.conf"
            upstream.write_text("upstream nocta_api { server unix:/verify/upstream.sock; }\n")
            extra_mounts = [
                "--mount",
                f"type=bind,src={host_path(tls_dir)},dst=/run/tls,readonly",
                "--mount",
                f"type=bind,src={host_path(upstream)},dst=/etc/nginx/upstream.conf,readonly",
            ]
            context = ssl.create_default_context(cafile=str(cert))
        gunicorn_env = os.environ.copy()
        gunicorn_fixture = []
        if tls:
            # This isolated HTTP-to-Unix-socket fixture verifies TLS at Nginx.
            # A Unix peer cannot satisfy the production TCP proxy trust rule.
            (root / "media_http_fixture_settings.py").write_text(
                "from nocta.settings.production import *\nSECURE_SSL_REDIRECT = False\n"
            )
            gunicorn_env["DJANGO_SETTINGS_MODULE"] = "media_http_fixture_settings"
            gunicorn_fixture = ["--pythonpath", str(root)]
        opener = (
            urllib.request.build_opener(urllib.request.HTTPSHandler(context=context))
            if tls
            else urllib.request.build_opener()
        )
        secrets_in_requests = []
        shared_network = os.environ.get("NOCTA_TEST_NETWORK_CONTAINER")
        network_args = (
            ["--network", "container:" + shared_network]
            if shared_network
            else ["-p", "127.0.0.1::8443" if tls else "127.0.0.1::8080"]
        )
        name_container = "nocta-media-http-" + uuid.uuid4().hex[:8]
        server = None
        created = False
        log = (root / "process.log").open("w")
        try:
            server = subprocess.Popen(
                [
                    sys.executable,
                    "-m",
                    "gunicorn",
                    "-c",
                    "deploy/gunicorn.conf.py",
                    *gunicorn_fixture,
                    "nocta.wsgi:application",
                    "--bind",
                    "unix:" + str(root / "upstream.sock"),
                    "--workers",
                    "1",
                    "--log-level",
                    "warning",
                ],
                cwd=ROOT,
                env=gunicorn_env,
                stdout=log,
                stderr=log,
            )
            subprocess.run(
                [
                    "docker",
                    "run",
                    "--rm",
                    "-d",
                    "--name",
                    name_container,
                    "--user",
                    f"{os.getuid()}:{os.getgid()}",
                    "--read-only",
                    "--tmpfs",
                    "/tmp:mode=1777",
                    *network_args,
                    "--cap-drop",
                    "ALL",
                    "--security-opt",
                    "no-new-privileges:true",
                    *extra_mounts,
                    "--mount",
                    f"type=bind,src={host_path(media)},dst=/srv/nocta/media,readonly",
                    "--mount",
                    f"type=bind,src={host_path(config)},dst=/etc/nginx/nocta.conf,readonly",
                    "--mount",
                    f"type=bind,src={host_path(root)},dst=/verify,readonly",
                    "--entrypoint",
                    "nginx",
                    "nginx:stable-alpine",
                    "-c",
                    "/etc/nginx/nocta.conf",
                    "-g",
                    "daemon off;",
                ],
                check=True,
                capture_output=True,
            )
            created = True
            mapping = (
                ("127.0.0.1:8443" if tls else "127.0.0.1:8080")
                if shared_network
                else subprocess.check_output(
                    ["docker", "port", name_container, "8443/tcp" if tls else "8080/tcp"], text=True
                ).strip()
            )
            scheme = "https://" if tls else "http://"
            base = scheme + mapping + "/api/v1/"
            print("Integration ingress started", flush=True)

            def call(path, data=None, access=None, method=None, headers=None, raw=None):
                h = {"Content-Type": "application/json", **(headers or {})}
                if access:
                    h["Authorization"] = "Bearer " + access
                req = urllib.request.Request(
                    base + path,
                    raw
                    if raw is not None
                    else (json.dumps(data).encode() if data is not None else None),
                    h,
                    method=method,
                )
                try:
                    with opener.open(req, timeout=20) as r:
                        body = r.read()
                        if body and "application/json" in r.headers.get("Content-Type", ""):
                            parsed = json.loads(body)
                            if isinstance(parsed, dict):
                                secrets_in_requests.extend(
                                    parsed[k] for k in ["access", "refresh"] if k in parsed
                                )
                                if "url" in parsed and "ticket=" in parsed["url"]:
                                    secrets_in_requests.append(parsed["url"].split("ticket=", 1)[1])
                        return (
                            r.status,
                            json.loads(body)
                            if body and "application/json" in r.headers.get("Content-Type", "")
                            else body,
                            dict(r.headers),
                        )
                except urllib.error.HTTPError as r:
                    return r.code, r.read(), dict(r.headers)

            for _ in range(40):
                try:
                    if call("health/live/")[0] == 200:
                        break
                except (urllib.error.URLError, OSError):
                    pass
                time.sleep(0.25)
            else:
                log.flush()
                print((root / "process.log").read_text())
                print("Ingress error log available through docker logs", flush=True)
                raise RuntimeError("Nginx/upstream did not become healthy")
            pair = call("auth/login/", {"username": name, "password": password})[1]
            second = call("auth/login/", {"username": name, "password": password})[1]
            status, t, _ = call("tracks/", {"title": "Synthetic HTTP verification"}, pair["access"])
            assert status == 201
            path = "tracks/" + t["id"] + "/"
            assert call(path + "publication/", {"status": "published"}, pair["access"])[0] == 400
            tone = root / "tone.wav"
            subprocess.run(
                ["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "sine=duration=1", "-y", str(tone)],
                check=True,
                capture_output=True,
            )
            content = tone.read_bytes()
            status, session, _ = call(
                path + "uploads/",
                {"expected_bytes": len(content), "sha256": hashlib.sha256(content).hexdigest()},
                pair["access"],
            )
            assert status == 201
            upload = "uploads/" + session["id"] + "/"
            boundary = uuid.uuid4().hex
            body = (
                f'--{boundary}\r\nContent-Disposition: form-data; name="file"; filename="tone.wav"\r\nContent-Type: audio/wav\r\n\r\n'.encode()
                + content
                + f"\r\n--{boundary}--\r\n".encode()
            )
            assert (
                call(
                    upload + "content/",
                    access=pair["access"],
                    method="PUT",
                    headers={"Content-Type": "multipart/form-data; boundary=" + boundary},
                    raw=body,
                )[0]
                == 200
            )
            assert call(upload + "complete/", {}, pair["access"])[0] == 202
            subprocess.run(
                [sys.executable, "manage.py", "process_audio", "--once"],
                cwd=ROOT,
                check=True,
                stdout=log,
                stderr=log,
                timeout=60,
            )
            status, result, _ = call(upload, access=pair["access"])
            assert status == 200 and result["state"] == "ready", result
            asset = AudioAsset.objects.get(track_id=t["id"])
            expected = (media / asset.playback_key).read_bytes()
            status, full, headers = call(path + "stream/", access=pair["access"])
            assert (
                status == 200
                and full == expected
                and headers["Content-Type"].startswith("audio/mpeg")
            )
            assert "private" in headers["Cache-Control"] and "no-store" in headers["Cache-Control"]
            for range_, start, end in [
                ("bytes=0-99", 0, 100),
                ("bytes=100-199", 100, 200),
                ("bytes=-20", len(expected) - 20, len(expected)),
                ("bytes=100-", 100, len(expected)),
            ]:
                status, body, h = call(
                    path + "stream/", access=pair["access"], headers={"Range": range_}
                )
                assert (
                    status == 206
                    and body == expected[start:end]
                    and int(h["Content-Length"]) == end - start
                )
                assert h["Content-Range"] == f"bytes {start}-{end - 1}/{len(expected)}"
            for invalid in ("bytes=999999999-", "bytes=10-1", "bytes=bad", "bytes=0-1,3-4"):
                status, _, h = call(
                    path + "stream/", access=pair["access"], headers={"Range": invalid}
                )
                assert status == 416 and h["Content-Range"] == f"bytes */{len(expected)}"
            status, body, h = call(
                path + "stream/",
                access=pair["access"],
                method="HEAD",
                headers={"Range": "bytes=0-9"},
            )
            assert status == 200 and body == b"" and int(h["Content-Length"]) == len(expected)
            assert (
                call(
                    path + "stream/",
                    access=pair["access"],
                    headers={"Range": "bytes=0-9", "If-Range": headers["ETag"]},
                )[0]
                == 206
            )
            assert (
                call(
                    path + "stream/",
                    access=pair["access"],
                    headers={"Range": "bytes=0-9", "If-Range": '"stale"'},
                )[0]
                == 200
            )
            assert call(path + "stream/")[0] == 404
            assert call(path + "waveform/", access=pair["access"])[1]["peaks"]
            ticket = call(path + "playback-ticket/", {}, pair["access"])[1]["url"].removeprefix(
                "/api/v1/"
            )
            assert call(ticket, headers={"Range": "bytes=0-9"})[0] == 206
            assert call(ticket, access=second["access"])[0] == 401
            assert call("auth/logout-current/", {}, pair["access"])[0] == 204
            assert call(ticket)[0] == 401
            ticket = call(path + "playback-ticket/", {}, second["access"])[1]["url"].removeprefix(
                "/api/v1/"
            )
            time.sleep(6)
            assert call(ticket)[0] == 401
            assert (
                call(
                    path, {"visibility": "public", "status": "published"}, second["access"], "PATCH"
                )[0]
                == 200
            )
            assert call(path + "stream/", headers={"Range": "bytes=0-99"})[0] == 206
            # M7: every fresh HTTP request must recheck live enforcement, including an issued ticket.
            from apps.moderation.models import Case
            from apps.moderation import services as moderation
            from django.contrib.auth.models import Permission

            reviewer = User.objects.create_user(
                username="review" + uuid.uuid4().hex[:10],
                email=uuid.uuid4().hex + "@example.com",
                is_staff=True,
            )
            reviewer.user_permissions.set(
                Permission.objects.filter(content_type__app_label="moderation")
            )
            case = Case.objects.create(track_id=t["id"], category="abuse")
            live_ticket = call(path + "playback-ticket/", {}, second["access"])[1][
                "url"
            ].removeprefix("/api/v1/")
            restriction = moderation.enforce(
                reviewer,
                case.pk,
                {
                    "revision": 0,
                    "scope": "content",
                    "kind": "quarantine",
                    "reason": "Synthetic delivery verification",
                    "confirm": True,
                },
            )
            for restricted_path in [path, path + "stream/", path + "waveform/", live_ticket]:
                assert call(restricted_path, access=second["access"])[0] == 404
            assert call(path + "stream/", headers={"Range": "bytes=0-99"})[0] == 404
            assert call(path + "playback-ticket/", {}, second["access"])[0] == 404
            moderation.restore(
                reviewer,
                case.pk,
                {
                    "revision": 1,
                    "scope": "content",
                    "action": restriction.pk,
                    "confirm": True,
                    "reason": "Synthetic restoration",
                },
            )
            assert call(path + "stream/", headers={"Range": "bytes=0-99"})[0] == 206
            suspended_case = Case.objects.create(account=user, category="abuse")
            suspension = moderation.enforce(
                reviewer,
                suspended_case.pk,
                {
                    "revision": 0,
                    "scope": "account",
                    "kind": "suspend",
                    "reason": "Synthetic account verification",
                    "confirm": True,
                },
            )
            assert call(path + "stream/", access=second["access"])[0] in {401, 403}
            assert call(path + "stream/")[0] == 404
            moderation.restore(
                reviewer,
                suspended_case.pk,
                {
                    "revision": 1,
                    "scope": "account",
                    "action": suspension.pk,
                    "confirm": True,
                    "reason": "Synthetic reinstatement",
                },
            )
            second = call("auth/login/", {"username": name, "password": password})[1]
            # Direct internal URI is rejected by Nginx, not a Django mock.
            try:
                opener.open(scheme + mapping + "/_protected/" + asset.playback_key, timeout=5)
                raise AssertionError("Internal media route exposed")
            except urllib.error.HTTPError as e:
                assert e.code == 404
            # Evidence-hold deletion is intentionally forbidden after the synthetic moderation review.
            assert call(path, access=second["access"], method="DELETE")[0] == 403
            assert call("auth/deactivate/", {"password": password}, second["access"])[0] == 204
            log.flush()
            emitted = (
                subprocess.check_output(
                    ["docker", "logs", name_container], stderr=subprocess.STDOUT
                )
                + (root / "process.log").read_bytes()
            )
            assert b"ticket=" not in emitted
            assert all(value.encode() not in emitted for value in secrets_in_requests)
            if tls:
                print(
                    "PASS production Nginx configuration: verified local TLS chain/hostname, safe logs, proxy headers, protected media and live enforcement",
                    flush=True,
                )
            print(
                "PASS real Nginx: upload -> separate isolated worker -> ready draft -> full GET/HEAD -> exact 206 slices/suffix/seeks -> 416 -> If-Range -> private no-store -> ticket session revocation/expiry -> public publish -> direct internal denial."
            )
        finally:
            if created:
                subprocess.run(
                    ["docker", "stop", name_container],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )
            if server:
                server.terminate()
                try:
                    server.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    server.kill()
                    server.wait()
            log.close()
            # Even a failed test never leaves a verified active throwaway account.
            User.objects.filter(pk=user.pk).update(is_active=False)


def host_path(path):
    outer = os.environ.get("NOCTA_DOCKER_HOST_ROOT")
    return Path(outer) / Path(path).relative_to(ROOT) if outer else Path(path)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tls", action="store_true")
    parser.add_argument("--docker-host-root")
    args = parser.parse_args()
    if args.tls:
        os.environ["NOCTA_VERIFY_TLS"] = "1"
    if args.docker_host_root:
        os.environ["NOCTA_DOCKER_HOST_ROOT"] = args.docker_host_root
    import psycopg
    from psycopg import sql
    from nocta.config import load_local_env

    load_local_env(ROOT / ".env")
    name = "nocta_media_http_" + uuid.uuid4().hex[:12]
    connection = psycopg.connect(
        dbname=os.environ.get("POSTGRES_DB", "nocta"),
        user=os.environ["POSTGRES_USER"],
        password=os.environ["POSTGRES_PASSWORD"],
        host=os.environ.get("POSTGRES_HOST", "127.0.0.1"),
        port=os.environ.get("POSTGRES_PORT", "5432"),
        autocommit=True,
    )
    connection.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(name)))
    os.environ["POSTGRES_DB"] = name
    try:
        verify()
    finally:
        from django.db import connections

        connections.close_all()
        connection.execute(sql.SQL("DROP DATABASE {} WITH (FORCE)").format(sql.Identifier(name)))
        connection.close()


if __name__ == "__main__":
    main()
