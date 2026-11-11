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
        for directory in ["media", "static", "tls"]:
            (root / directory).mkdir(mode=0o700)
        env = root / "runtime.env"
        env.write_text("DJANGO_SETTINGS_MODULE=nocta.settings.production\n")
        env.chmod(0o600)
        password = root / "admin.password"
        password.write_text(secrets.token_urlsafe(32))
        password.chmod(0o600)
        values = {
            "NOCTA_IMAGE": "nocta-local-configuration-check:only",
            "NOCTA_RUNTIME_ENV_FILE": str(env),
            "NOCTA_MIGRATION_ENV_FILE": str(env),
            "NOCTA_DB_ADMIN_PASSWORD_FILE": str(password),
            "NOCTA_MEDIA_DIR": str(root / "media"),
            "NOCTA_STATIC_DIR": str(root / "static"),
            "NOCTA_TLS_DIR": str(root / "tls"),
        }
        result = subprocess.run(
            [
                "docker",
                "compose",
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
        )
        for name in ["web", "worker", "nginx"]:
            item = services[name]
            assert item["user"] == "1000:1000" and item["read_only"] and "ALL" in item["cap_drop"]
            assert any("no-new-privileges" in s for s in item["security_opt"])
            assert item["mem_limit"] and item["cpus"]
            assert all(path.startswith("/") for path in item.get("tmpfs", []))
        assert config["networks"]["backend"]["internal"] is True
        assert any("seccomp" in s for s in services["worker"]["security_opt"])
    print(
        "PASS production Compose rendering: private database/upstreams, non-root, read-only, resource configuration, dropped capabilities and scoped worker policy"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
