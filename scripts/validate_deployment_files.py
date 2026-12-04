"""Render deployment configuration with disposable placeholders, without printing secrets."""

import json
import os
import secrets
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main():
    with tempfile.TemporaryDirectory(prefix="nocta-config-") as tmp:
        root = Path(tmp)
        for directory in ["media", "static", "frontend", "tls"]:
            (root / directory).mkdir(mode=0o700)
        env = root / "runtime.env"
        env.write_text(
            "DJANGO_SETTINGS_MODULE=nocta.settings.production\nDJANGO_SECRET_KEY=synthetic-shared-key\n"
        )
        env.chmod(0o600)
        email = root / "email.env"
        email.write_text(
            "EMAIL_HOST=smtp.example.invalid\nEMAIL_HOST_USER=synthetic-account\n"
            "EMAIL_HOST_PASSWORD=synthetic-password\nDEFAULT_FROM_EMAIL=nocta@example.invalid\n"
            "DJANGO_SECRET_KEY=ignored-worker-file-override\n"
        )
        email.chmod(0o600)
        password = root / "admin.password"
        password.write_text(secrets.token_urlsafe(32))
        password.chmod(0o600)
        values = {
            "NOCTA_WORKER_PIDS_LIMIT": "",
            "NOCTA_IMAGE": "nocta-local-configuration-check:only",
            "NOCTA_RUNTIME_ENV_FILE": str(env),
            "NOCTA_EMAIL_ENV_FILE": str(email),
            "NOCTA_MIGRATION_ENV_FILE": str(env),
            "NOCTA_DB_ADMIN_PASSWORD_FILE": str(password),
            "NOCTA_MEDIA_DIR": str(root / "media"),
            "NOCTA_STATIC_DIR": str(root / "static"),
            "NOCTA_FRONTEND_DIR": str(root / "frontend"),
            "NOCTA_TLS_DIR": str(root / "tls"),
        }
        result = subprocess.run(
            [
                "docker",
                "compose",
                "--profile",
                "email",
                "-f",
                str(ROOT / "deploy/compose.production.yaml"),
                "config",
                "--quiet",
            ],
            env={**os.environ, **values},
            capture_output=True,
        )
        if result.returncode:
            raise RuntimeError("Production Compose rendering failed; no secret values printed")
        rendered = subprocess.check_output(
            [
                "docker",
                "compose",
                "--profile",
                "email",
                "-f",
                str(ROOT / "deploy/compose.production.yaml"),
                "config",
                "--format",
                "json",
            ],
            env={**os.environ, **values},
        )
        config = json.loads(rendered)
        services = config["services"]
        assert (
            "ports" not in services["db"]
            and "ports" not in services["web"]
            and "ports" not in services["worker"]
            and "ports" not in services["email-worker"]
        )
        for name in ["web", "worker", "email-worker", "nginx"]:
            item = services[name]
            assert item["user"] == "1000:1000" and item["read_only"] and "ALL" in item["cap_drop"]
            assert any("no-new-privileges" in s for s in item["security_opt"])
            assert item["mem_limit"] and item["cpus"]
            assert all(path.startswith("/") for path in item.get("tmpfs", []))
        (frontend_mount,) = [
            mount
            for mount in services["nginx"]["volumes"]
            if mount["target"] == "/srv/nocta/frontend"
        ]
        assert frontend_mount["type"] == "bind"
        assert frontend_mount["source"] == str(root / "frontend")
        assert frontend_mount["read_only"]
        assert not frontend_mount.get("bind", {}).get("create_host_path", False)
        assert config["networks"]["backend"]["internal"] is True
        assert any("seccomp" in s for s in services["worker"]["security_opt"])
        audio = services["worker"]
        assert "apparmor=nocta-media-worker" in audio["security_opt"]
        assert audio["command"] == ["python", "manage.py", "process_audio"]
        assert audio["init"] is True
        assert audio["stop_grace_period"] == "15m0s"
        assert (audio["cpus"], int(audio["mem_limit"]), audio["pids_limit"]) == (
            1,
            768 * 1024**2,
            64,
        )
        with_apparmor = json.loads(
            subprocess.check_output(
                [
                    "docker",
                    "compose",
                    "-f",
                    str(ROOT / "deploy/compose.production.yaml"),
                    "-f",
                    str(ROOT / "deploy/compose.apparmor.yaml"),
                    "config",
                    "--format",
                    "json",
                ],
                env={**os.environ, **values, "NOCTA_WORKER_PIDS_LIMIT": "80"},
            )
        )["services"]["worker"]
        assert with_apparmor == {
            **audio,
            "pids_limit": 80,
        }
        worker = services["email-worker"]
        assert worker["image"] == services["web"]["image"]
        assert worker["command"] == ["python", "manage.py", "process_email", "--require-release"]
        assert worker["healthcheck"]["test"] == [
            "CMD",
            "python",
            "manage.py",
            "process_email",
            "--health",
        ]
        assert not worker.get("volumes")
        assert worker["restart"] == "unless-stopped"
        assert worker["profiles"] == ["email"]
        assert worker["depends_on"]["db"]["condition"] == "service_healthy"
        assert set(worker["networks"]) == {"backend", "smtp_egress"}
        assert worker["networks"]["smtp_egress"]["gw_priority"] == 1
        assert config["networks"]["smtp_egress"]["name"] == "nocta-smtp"
        assert config["networks"]["smtp_egress"]["external"] is True
        assert {
            name
            for name, service in services.items()
            if "smtp_egress" in service.get("networks", {})
        } == {"email-worker"}
        assert set(services["worker"]["networks"]) == {"backend"}
        assert set(services["web"]["networks"]) == {"backend", "edge"}
        assert (
            worker["environment"]["DJANGO_SECRET_KEY"]
            == services["web"]["environment"]["DJANGO_SECRET_KEY"]
        )
        for key in ("EMAIL_HOST", "EMAIL_HOST_USER", "EMAIL_HOST_PASSWORD", "DEFAULT_FROM_EMAIL"):
            assert worker["environment"][key]
            assert key not in services["web"]["environment"]
            assert key not in services["worker"]["environment"]
    print(
        "PASS production Compose rendering: private database/upstreams, non-root, read-only, resource configuration, dropped capabilities, scoped worker policy and isolated email service"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
