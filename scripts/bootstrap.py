"""Repeatable local/release initialization. Does not start long-running processes."""

import os
import sys
from pathlib import Path

# Support `python scripts/bootstrap.py` from any working directory.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "nocta.settings.development")

import django
from django.conf import settings
from django.core.management import call_command


def main():
    django.setup()
    call_command("check", databases=["default"])
    call_command("migrate", interactive=False)
    call_command("createcachetable")
    settings.MEDIA_ROOT.mkdir(parents=True, exist_ok=True)
    print("Initialized database, cache table and private media directory.")


if __name__ == "__main__":
    main()
