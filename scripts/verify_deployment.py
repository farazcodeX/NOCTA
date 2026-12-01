"""Disposable full production-Compose topology with local TLS and dedicated DB roles."""

import argparse
import json
import secrets
import socket
import ssl
import subprocess
import sys
import tempfile
import urllib.request
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--image", default="nocta-m8-production")
    parser.add_argument("--local-drill", action="store_true")
    args = parser.parse_args()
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
            "        - subnet: 192.0.2.0/28\n"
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
            run(
                compose + ["up", "-d", "--wait", "web", "worker", "nginx"],
                "application/worker/TLS ingress startup",
            )
            web = run(compose + ["ps", "-q", "web"], "web identity").decode().strip()
            worker = run(compose + ["ps", "-q", "worker"], "worker identity").decode().strip()
            run(
                ["docker", "exec", web, "python", "scripts/check_production.py", "--database"],
                "runtime release validation",
            )
            opener = urllib.request.build_opener(
                urllib.request.HTTPSHandler(context=ssl.create_default_context(cafile=str(cert)))
            )
            for endpoint in ["live", "ready"]:
                with opener.open(
                    f"https://127.0.0.1:{port}/api/v1/health/{endpoint}/", timeout=10
                ) as response:
                    assert response.status == 200 and json.loads(response.read())["status"] == "ok"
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
