"""Disposable full production-Compose topology with local TLS and dedicated DB roles."""

import argparse
import json
import os
import secrets
import socket
import ssl
import subprocess
import sys
import tempfile
import urllib.error
import urllib.request
import uuid
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]


def verify_ingress(origin, cert, frontend):
    opener = urllib.request.build_opener(
        urllib.request.HTTPSHandler(context=ssl.create_default_context(cafile=str(cert)))
    )

    def assert_response(path, status):
        try:
            response = opener.open(origin + path, timeout=10)
        except urllib.error.HTTPError as error:
            response = error
        with response:
            assert response.status == status, (path, response.status)
            assert response.geturl() == origin + path, (path, "unexpected redirect")
            return response.headers, response.read()

    index = (frontend / "index.html").read_bytes()
    for path in ("/", "/search", "/studio/tracks"):
        headers, body = assert_response(path, 200)
        assert headers.get_content_type() == "text/html" and body == index
        assert headers["X-Content-Type-Options"] == "nosniff"
    for pattern, expected in (("*.js", "javascript"), ("*.css", "text/css")):
        asset = next((frontend / "assets").glob(pattern))
        headers, body = assert_response("/assets/" + asset.name, 200)
        assert expected in headers.get_content_type() and body == asset.read_bytes()
    headers, body = assert_response("/appearance.js", 200)
    assert "javascript" in headers.get_content_type()
    assert body == (frontend / "appearance.js").read_bytes()
    for endpoint in ("live", "ready"):
        _, body = assert_response(f"/api/v1/health/{endpoint}/", 200)
        assert json.loads(body)["status"] == "ok"
    headers, body = assert_response("/api/v1/search/?q=staging", 200)
    assert headers.get_content_type() == "application/json" and isinstance(json.loads(body), dict)
    headers, _ = assert_response("/api/v1/me/", 401)
    assert headers.get_content_type() == "application/json"
    headers, _ = assert_response("/admin/login/", 200)
    assert all(
        flag in headers["Set-Cookie"] for flag in ("csrftoken=", "Path=/", "SameSite=Lax", "Secure")
    )
    assert "Domain=" not in headers["Set-Cookie"]
    for path in (
        "/assets/missing.js",
        "/missing.woff2",
        "/static/missing.css",
        "/api/v1/no-such-operation/",
        "/media/private.mp3",
        "/_protected/private.mp3",
        "/_protected_head/private.mp3",
    ):
        _, body = assert_response(path, 404)
        assert body != index
    parsed = urlsplit(origin)
    try:
        urllib.request.urlopen(f"http://{parsed.netloc}/", timeout=10).close()
    except urllib.error.HTTPError as error:
        assert error.code == 400
    else:
        raise AssertionError("The TLS-only ingress accepted plaintext HTTP")
    print(
        "PASS trusted TLS, SPA routes, asset MIME, backend API, cookies and private paths",
        flush=True,
    )


def verify_prepared_playback(origin, cert, password, expected):
    opener = urllib.request.build_opener(
        urllib.request.ProxyHandler({}),
        urllib.request.HTTPSHandler(context=ssl.create_default_context(cafile=str(cert))),
    )

    def request(path, status, *, method="GET", data=None, headers=None):
        body = json.dumps(data).encode() if data is not None else None
        headers = {"Content-Type": "application/json", **(headers or {})}
        call = urllib.request.Request(origin + path, data=body, headers=headers, method=method)
        try:
            response = opener.open(call, timeout=10)
        except urllib.error.HTTPError as error:
            response = error
        with response:
            assert response.status == status, (method, status, response.status)
            return response.headers, response.read()

    path = "/api/v1/tracks/46464646-4646-4646-8464-000000000003"
    _, body = request(
        "/api/v1/auth/login/",
        200,
        method="POST",
        data={"username": "staging_owner", "password": password},
    )
    auth = {"Authorization": "Bearer " + json.loads(body)["access"]}
    _, body = request(path + "/playback-ticket/", 200, method="POST", data={}, headers=auth)
    ticket = json.loads(body)["url"]
    assert ticket.startswith(path + "/stream/?ticket=")
    headers, body = request(ticket, 200)
    assert body == expected and headers.get_content_type() == "audio/mpeg"
    assert "no-store" in headers["Cache-Control"] and "X-Accel-Redirect" not in headers

    span = {"Range": "bytes=32-95"}
    headers, body = request(ticket, 206, headers=span)
    assert headers["Content-Range"] == f"bytes 32-95/{len(expected)}" and body == expected[32:96]
    headers, body = request(ticket, 200, method="HEAD", headers=span)
    assert int(headers["Content-Length"]) == len(expected) and body == b""
    assert "Content-Range" not in headers
    headers, _ = request(ticket, 416, headers={"Range": f"bytes={len(expected)}-"})
    assert headers["Content-Range"] == f"bytes */{len(expected)}"
    _, body = request(ticket, 200, headers={**span, "If-Range": '"stale"'})
    assert body == expected

    request("/api/v1/auth/logout-current/", 204, method="POST", data={}, headers=auth)
    request(ticket, 401, headers=span)
    print("PASS prepared HTTPS playback: GET, HEAD, byte range, 416, If-Range and revocation")


def verify_browser(compose, run, origin, cert, root):
    password = secrets.token_urlsafe(24)
    prepared = root / "media" / "playback" / "staging-prepared.mp3"
    prepared.parent.mkdir(mode=0o700, exist_ok=True)
    subprocess.run(
        [
            "ffmpeg",
            "-nostdin",
            "-v",
            "error",
            "-f",
            "lavfi",
            "-i",
            "sine=frequency=330:duration=30",
            "-threads",
            "1",
            "-b:a",
            "128k",
            str(prepared),
        ],
        check=True,
    )
    prepared.chmod(0o600)
    # Prepared playback fixtures have no upload sessions or processing jobs.
    run(
        compose
        + [
            "exec",
            "-T",
            "web",
            "python",
            "manage.py",
            "shell",
            "-c",
            f"""
from django.contrib.auth import get_user_model
from django.utils import timezone
from apps.audio.models import AudioAsset
from apps.catalog.models import Track

user = get_user_model()
owner = user.objects.create_user(
    username="staging_owner", email="staging_owner@example.test", password={password!r},
    verified=True,
)
user.objects.create_user(
    username="staging_viewer", email="staging_viewer@example.test", password={password!r},
    verified=True,
)
for number, title, visibility in [
    (1, "Staging prepared one", "public"),
    (2, "Staging prepared two", "public"),
    (3, "Staging prepared private", "private"),
]:
    track = Track.objects.create(
        id=f"46464646-4646-4646-8464-{{number:012d}}", owner=owner, title=title,
        visibility=visibility, status="published", published_at=timezone.now(),
    )
    AudioAsset.objects.create(
        track=track, state="ready", playback_key="playback/staging-prepared.mp3",
        original_bytes=0, reserved_bytes=0, duration=30, waveform=[0.25, 0.6, 0.9] * 10,
    )
""",
        ],
        "disposable browser account and prepared playback setup",
    )
    verify_prepared_playback(origin, cert, password, prepared.read_bytes())
    audio = root / "tone.wav"
    subprocess.run(
        [
            "ffmpeg",
            "-nostdin",
            "-v",
            "error",
            "-f",
            "lavfi",
            "-i",
            "sine=frequency=440:duration=2",
            str(audio),
        ],
        check=True,
    )
    # Chromium prefers a pre-existing legacy NSS DB in the user's home over XDG.
    # Give this subprocess its own home so it never changes the operator's trust.
    browser_home = root / "browser-home"
    nss_db = browser_home / ".pki" / "nssdb"
    nss_db.mkdir(parents=True)
    subprocess.run(["certutil", "-N", "-d", f"sql:{nss_db}", "--empty-password"], check=True)
    subprocess.run(
        [
            "certutil",
            "-A",
            "-d",
            f"sql:{nss_db}",
            "-n",
            "NOCTA local TLS",
            "-t",
            "C,,",
            "-i",
            str(cert),
        ],
        check=True,
    )
    subprocess.run(
        [
            "node",
            "node_modules/@playwright/test/cli.js",
            "test",
            "-c",
            "playwright.staging.config.js",
        ],
        cwd=ROOT / "frontend",
        env={
            **os.environ,
            "NOCTA_STAGING_ORIGIN": origin,
            "NOCTA_STAGING_TEST_PASSWORD": password,
            "NOCTA_STAGING_TEST_WAV": str(audio),
            "NOCTA_STAGING_BROWSER_OUTPUT": str(
                Path(os.environ.get("NOCTA_STAGING_BROWSER_OUTPUT", root / "browser")).resolve()
            ),
            "NODE_EXTRA_CA_CERTS": str(cert),
            "HOME": str(browser_home),
            "XDG_DATA_HOME": str(browser_home),
        },
        check=True,
    )
    run(
        compose
        + [
            "exec",
            "-T",
            "web",
            "python",
            "manage.py",
            "shell",
            "-c",
            "from hashlib import sha256;"
            "from django.conf import settings;"
            "from apps.accounts.models import AccountEmailDelivery;"
            "from apps.audio.models import ProcessingJob;"
            "job = ProcessingJob.objects.select_related('version').get("
            "version__track__title='M45 private audio');"
            "assert job.state == job.version.state == 'queued';"
            "source = settings.MEDIA_ROOT / job.version.original_key;"
            "assert source.stat().st_size == job.version.original_bytes;"
            "assert sha256(source.read_bytes()).hexdigest() == job.version.sha256;"
            "assert AccountEmailDelivery.objects.filter(state='pending', "
            "challenge__purpose='verify', challenge__user__username='staging_new').exists()",
        ],
        "queued upload, private source bytes and pending verification email",
    )
    print("PASS persisted Studio upload, matching source digest and pending verification email")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--image", default="nocta-m8-production")
    parser.add_argument("--local-drill", action="store_true")
    parser.add_argument("--frontend-dist", type=Path, default=ROOT / "frontend/dist")
    parser.add_argument(
        "--ingress-only", action="store_true", help="Exercise web and TLS without starting workers"
    )
    parser.add_argument(
        "--browser", action="store_true", help="Run the Playwright private staging checks"
    )
    args = parser.parse_args()
    if args.browser and not args.ingress_only:
        parser.error("--browser is the ingress-only browser smoke; use --ingress-only.")
    frontend = args.frontend_dist.resolve()
    if not (frontend / "index.html").is_file() or not (frontend / "assets").is_dir():
        parser.error("Build the React application first and pass its output as --frontend-dist.")
    if not args.ingress_only:
        host_gate = subprocess.run(
            [sys.executable, str(ROOT / "scripts/deployment_preflight.py"), "--apparmor-only"],
        )
        if host_gate.returncode:
            parser.exit(
                1, "Production topology drill requires both AppArmor profiles in enforce mode.\n"
            )
    project = "nocta-release-drill-" + uuid.uuid4().hex[:8]
    with tempfile.TemporaryDirectory(prefix="nocta-release-") as tmp:
        root = Path(tmp)
        for name in ["media", "static", "tls"]:
            (root / name).mkdir(mode=0o700)
        admin_password = secrets.token_urlsafe(40)
        passwords = {name: secrets.token_urlsafe(40) for name in ["migration", "runtime", "backup"]}
        secret = root / "admin.password"
        secret.write_text(admin_password)
        secret.chmod(0o600)
        cert = root / "tls/fullchain.pem"
        key = root / "tls/privkey.pem"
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
        key.chmod(0o600)
        base = {
            "DJANGO_SETTINGS_MODULE": "nocta.settings.production",
            "DJANGO_SECRET_KEY": secrets.token_urlsafe(64),
            "NOCTA_JWT_SIGNING_KEY": secrets.token_urlsafe(64),
            "DJANGO_ALLOWED_HOSTS": "127.0.0.1,localhost",
            "POSTGRES_DB": "nocta",
            "POSTGRES_HOST": "db",
            "POSTGRES_PORT": "5432",
            "POSTGRES_SSLMODE": "disable",
            "NOCTA_DATABASE_LOCAL_NETWORK": "true",
            "NOCTA_DELIVERY": "nginx",
            "NOCTA_TRUST_PROXY": "true",
            "NOCTA_TRUSTED_PROXIES": "192.0.2.2",
            "EMAIL_HOST": "smtp.example.invalid",
            "EMAIL_USE_TLS": "true",
            "DEFAULT_FROM_EMAIL": "nocta@example.invalid",
        }

        def envfile(name, values):
            path = root / name
            path.write_text("".join(k + "=" + v + "\n" for k, v in values.items()))
            path.chmod(0o600)
            return path

        runtime = envfile(
            "runtime.env",
            {**base, "POSTGRES_USER": "nocta_runtime", "POSTGRES_PASSWORD": passwords["runtime"]},
        )
        migration = envfile(
            "migration.env",
            {
                **base,
                "POSTGRES_USER": "nocta_migration",
                "POSTGRES_PASSWORD": passwords["migration"],
            },
        )
        admin = envfile(
            "administrator.env",
            {
                "PGHOST": "db",
                "PGPORT": "5432",
                "PGDATABASE": "postgres",
                "PGUSER": "postgres",
                "PGPASSWORD": admin_password,
                **{"NOCTA_" + k.upper() + "_PASSWORD": v for k, v in passwords.items()},
            },
        )
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]
        image = json.loads(
            subprocess.check_output(["docker", "image", "inspect", args.image], text=True)
        )[0]["Id"]
        compose_env = envfile(
            "compose.env",
            {
                "NOCTA_IMAGE": image,
                "NOCTA_RUNTIME_ENV_FILE": str(runtime),
                "NOCTA_MIGRATION_ENV_FILE": str(migration),
                "NOCTA_DB_ADMIN_PASSWORD_FILE": str(secret),
                "NOCTA_MEDIA_DIR": str(root / "media"),
                "NOCTA_STATIC_DIR": str(root / "static"),
                "NOCTA_FRONTEND_DIR": str(frontend),
                "NOCTA_TLS_DIR": str(root / "tls"),
                "NOCTA_BIND_ADDRESS": "127.0.0.1",
                "NOCTA_HTTPS_PORT": str(port),
            },
        )
        compose = [
            "docker",
            "compose",
            "--env-file",
            str(compose_env),
            "-p",
            project,
            "-f",
            str(ROOT / "deploy/compose.production.yaml"),
        ]

        # TEST-NET-1 is used only by the disposable Compose project.
        overlay = root / "trusted-peer.yaml"
        overlay.write_text(
            "services:\n  nginx:\n    networks:\n      edge:\n"
            "        ipv4_address: 192.0.2.2\n"
            "networks:\n  edge:\n    ipam:\n      config:\n"
            "        - subnet: 192.0.2.0/28\n          ip_range: 192.0.2.8/29\n"
        )
        compose += ["-f", str(overlay)]

        def run(command, label):
            result = subprocess.run(command, cwd=ROOT, capture_output=True)
            if result.returncode:
                diagnostic = Path("/tmp/nocta-deployment-child.log")
                diagnostic.write_bytes(result.stdout + result.stderr)
                diagnostic.chmod(0o600)
                raise RuntimeError("Deployment drill failed at " + label)
            return result.stdout

        try:
            run(compose + ["config", "--quiet"], "configuration")
            run(compose + ["up", "-d", "--wait", "db"], "database startup")
            provision = [
                "docker",
                "run",
                "--rm",
                "--network",
                project + "_backend",
                "--env-file",
                str(admin),
                image,
                "python",
                "scripts/provision_database.py",
                "--database",
                "nocta",
                "--migration-role",
                "nocta_migration",
                "--runtime-role",
                "nocta_runtime",
                "--backup-role",
                "nocta_backup",
                "--confirm",
            ]
            run(provision + ["--initialize"], "dedicated role/database initialization")
            run(
                compose + ["--profile", "release", "run", "--rm", "release"],
                "one-off migrations/cache/static initialization",
            )
            run(provision, "post-migration restricted grants")
            services = ["web", "nginx"] if args.ingress_only else ["web", "worker", "nginx"]
            run(compose + ["up", "-d", "--wait", *services], "application/TLS ingress startup")
            web = run(compose + ["ps", "-q", "web"], "web identity").decode().strip()
            run(
                ["docker", "exec", web, "python", "scripts/check_production.py", "--database"],
                "runtime release validation",
            )
            run(compose + ["exec", "-T", "nginx", "nginx", "-t"], "Nginx syntax")
            loaded = run(compose + ["exec", "-T", "nginx", "nginx", "-T"], "Nginx effective config")
            assert b"root /srv/nocta/frontend;" in loaded and b"server web:8000;" in loaded
            print("PASS Nginx syntax and effective upstream configuration", flush=True)
            origin = f"https://127.0.0.1:{port}"
            print(f"Loopback staging origin: {origin}", flush=True)
            verify_ingress(origin, cert, frontend)
            if args.browser:
                verify_browser(compose, run, origin, cert, root)
            if args.ingress_only:
                print("PASS ingress-only drill; audio and email workers were not run")
                return 0
            worker = run(compose + ["ps", "-q", "worker"], "worker identity").decode().strip()
            command = [
                sys.executable,
                str(ROOT / "scripts/deployment_preflight.py"),
                "--worker",
                worker,
            ]
            preflight = subprocess.run(command, capture_output=True, text=True)
            try:
                security = json.loads(preflight.stdout)
            except ValueError:
                raise RuntimeError(
                    "Worker isolation preflight did not produce valid evidence"
                ) from None
            if preflight.returncode and (
                not args.local_drill
                or set(security.get("failures", [])) - {"enforced_cgroup_bounds"}
            ):
                raise RuntimeError("Worker isolation preflight failed")
            print(
                json.dumps(
                    {
                        "production_compose_started": True,
                        "dedicated_roles": True,
                        "runtime_release_check": True,
                        "local_tls_liveness_readiness": True,
                        "worker_security": security,
                        "public_tls_or_smtp_verified": False,
                        "production_security_gate_passed": preflight.returncode == 0
                        and security.get("apparmor_enforced", False),
                    },
                    sort_keys=True,
                )
            )
        finally:
            subprocess.run(
                compose + ["down", "--volumes", "--remove-orphans"],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
