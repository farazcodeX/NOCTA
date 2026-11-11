"""Regenerate canonical OpenAPI, or fail CI when the committed artifact drifts."""

import argparse
import json
import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "nocta.settings.test")
    import django

    django.setup()
    from django.core.management import call_command

    root = Path(__file__).resolve().parents[1]
    with tempfile.TemporaryDirectory() as tmp:
        generated = Path(tmp) / "openapi.json"
        call_command(
            "spectacular",
            file=str(generated),
            format="openapi-json",
            validate=True,
            fail_on_warn=True,
        )
        content = (
            json.dumps(
                json.loads(generated.read_text()), sort_keys=True, indent=2, ensure_ascii=False
            )
            + "\n"
        )
    artifact = root / "docs/openapi.json"
    if args.check:
        if not artifact.exists() or artifact.read_text() != content:
            print("OpenAPI artifact drift: run python scripts/export_openapi.py", file=sys.stderr)
            return 1
        print("OpenAPI artifact matches strict generated schema.")
    else:
        artifact.write_text(content)
        print("Generated and strictly validated docs/openapi.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
