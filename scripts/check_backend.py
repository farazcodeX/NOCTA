"""Run the backend checks with test settings, even after a development shell setup."""

import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def main():
    from nocta.config import load_local_env

    load_local_env(ROOT / ".env")
    # Select test settings explicitly: shell/environment takes precedence over
    # pytest.ini, so relying only on that file accidentally enables dev throttles.
    os.environ["DJANGO_SETTINGS_MODULE"] = "nocta.settings.test"
    with tempfile.TemporaryDirectory(prefix="nocta-check-") as directory:
        commands = [
            ["-m", "ruff", "check", "."],
            ["-m", "ruff", "format", "--check", "."],
            ["manage.py", "check", "--database", "default"],
            ["-m", "pytest", "--ds=nocta.settings.test", "-q"],
            ["manage.py", "makemigrations", "--check", "--dry-run"],
            ["scripts/export_openapi.py", "--check"],
            ["scripts/export_api_reference.py", "--check"],
            [
                "manage.py",
                "spectacular",
                "--file",
                str(Path(directory) / "openapi.yaml"),
                "--validate",
                "--fail-on-warn",
            ],
        ]
        for command in commands:
            print("Running:", " ".join(command), flush=True)
            result = subprocess.run([sys.executable, *command], cwd=ROOT)
            if result.returncode:
                return result.returncode
    return 0


if __name__ == "__main__":
    sys.exit(main())
