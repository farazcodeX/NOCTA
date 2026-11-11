"""Generate configuration inventory from setting declarations, never live values."""

import ast
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main():
    entries = {}
    required = {
        "DJANGO_SECRET_KEY",
        "DJANGO_ALLOWED_HOSTS",
        "POSTGRES_DB",
        "POSTGRES_USER",
        "POSTGRES_PASSWORD",
        "POSTGRES_HOST",
    }
    for path in [ROOT / "nocta/settings/base.py", ROOT / "nocta/settings/production.py"]:
        tree = ast.parse(path.read_text())
        for node in ast.walk(tree):
            if (
                isinstance(node, ast.Call)
                and node.args
                and isinstance(node.args[0], ast.Constant)
                and isinstance(node.args[0].value, str)
            ):
                func = ast.unparse(node.func)
                if func not in {"os.getenv", "os.environ.get", "env_int", "env_bool", "env_list"}:
                    continue
                name = node.args[0].value
                default = ast.unparse(node.args[1]) if len(node.args) > 1 else "unset"
                entries[name] = (default, path.name)
            if (
                isinstance(node, ast.For)
                and isinstance(node.iter, ast.Call)
                and isinstance(node.iter.func, ast.Attribute)
                and node.iter.func.attr == "items"
                and isinstance(node.iter.func.value, ast.Dict)
            ):
                for key, value in zip(node.iter.func.value.keys, node.iter.func.value.values):
                    if (
                        isinstance(key, ast.Constant)
                        and isinstance(value, ast.Constant)
                        and isinstance(key.value, str)
                        and re.fullmatch(r"[0-9]+/(hour|minute|second|day)", str(value.value))
                    ):
                        entries["NOCTA_RATE_" + key.value.upper()] = (repr(value.value), path.name)
    for scope in ["upload", "media", "upload_complete", "media_retry", "playback_ticket"]:
        entries["NOCTA_RATE_" + scope.upper()] = (
            repr("2000/hour" if scope == "media" else "30/hour"),
            "base.py",
        )
    lines = [
        "# Generated application configuration inventory",
        "",
        "Regenerate with `python scripts/configuration_reference.py`. Values below are code defaults, never the running environment. Production settings and `scripts/check_production.py` apply additional release checks. See PRODUCTION_CONFIGURATION.md for secret provisioning, required infrastructure and libpq/control-plane variables.",
        "",
        "| Variable | Code default | Declaration | Production |",
        "|---|---|---|---|",
    ]
    for name, (default, source) in sorted(entries.items()):
        lines.append(
            f"| `{name}` | `{default}` | `{source}` | "
            + ("Required" if name in required else "See release policy")
            + " |"
        )
    (ROOT / "docs/CONFIGURATION_INVENTORY.md").write_text("\n".join(lines) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
