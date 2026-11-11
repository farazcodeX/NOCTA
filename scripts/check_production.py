"""Fail closed on release configuration problems; never prints setting values."""

import argparse
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--database", action="store_true")
    args = parser.parse_args()
    failures = []
    if os.getenv("DJANGO_SETTINGS_MODULE") != "nocta.settings.production":
        failures.append("DJANGO_SETTINGS_MODULE")
    try:
        import django

        django.setup()
        from django.conf import settings

        if settings.DEBUG:
            failures.append("DEBUG")
        for name in ["EMAIL_HOST", "DEFAULT_FROM_EMAIL", "NOCTA_JWT_SIGNING_KEY"]:
            if not os.getenv(name) or "localhost" in os.getenv(name, ""):
                failures.append(name)
        if not settings.EMAIL_USE_TLS:
            failures.append("EMAIL_USE_TLS")
        local = os.getenv("NOCTA_DATABASE_LOCAL_NETWORK") == "true"
        mode = settings.DATABASES["default"]["OPTIONS"]["sslmode"]
        if not local and (
            mode != "verify-full" or not settings.DATABASES["default"]["OPTIONS"].get("sslrootcert")
        ):
            failures.append("POSTGRES_SSLMODE/POSTGRES_SSLROOTCERT")
        if not settings.SECURE_PROXY_SSL_HEADER or settings.REST_FRAMEWORK["NUM_PROXIES"] != 1:
            failures.append("trusted proxy configuration")
        for name in ["MEDIA_ROOT", "STATIC_ROOT"]:
            path = getattr(settings, name)
            if not path.is_absolute() or not path.is_dir():
                failures.append(name)
        if args.database:
            import psycopg
            from nocta.operations.database import check_runtime

            db = settings.DATABASES["default"]
            with psycopg.connect(
                dbname=db["NAME"],
                user=db["USER"],
                password=db["PASSWORD"],
                host=db["HOST"],
                port=db["PORT"],
                **{
                    k: v
                    for k, v in db["OPTIONS"].items()
                    if k in ["sslmode", "sslrootcert", "connect_timeout"]
                },
            ) as conn:
                check_runtime(conn)
    except Exception:
        failures.append("Django/database initialization or privilege validation")
    if failures:
        print(
            "Production validation failed for: " + ", ".join(sorted(set(failures))), file=sys.stderr
        )
        return 1
    print(
        "Production configuration checks passed. Public TLS, SMTP delivery, backups and host isolation still require deployment verification."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
