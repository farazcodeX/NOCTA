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
        if not os.getenv("NOCTA_JWT_SIGNING_KEY"):
            failures.append("NOCTA_JWT_SIGNING_KEY")
        local = os.getenv("NOCTA_DATABASE_LOCAL_NETWORK") == "true"
        mode = settings.DATABASES["default"]["OPTIONS"]["sslmode"]
        if not local and (
            mode != "verify-full" or not settings.DATABASES["default"]["OPTIONS"].get("sslrootcert")
        ):
            failures.append("POSTGRES_SSLMODE/POSTGRES_SSLROOTCERT")
        if (
            settings.SECURE_PROXY_SSL_HEADER != ("HTTP_X_FORWARDED_PROTO", "https")
            or not settings.NOCTA_TRUSTED_PROXIES
            or settings.USE_X_FORWARDED_HOST
            or settings.REST_FRAMEWORK["NUM_PROXIES"]
        ):
            failures.append("trusted proxy configuration")
        if (
            not settings.SECURE_SSL_REDIRECT
            or not settings.SESSION_COOKIE_SECURE
            or not settings.SESSION_COOKIE_HTTPONLY
            or not settings.CSRF_COOKIE_SECURE
            or settings.SESSION_COOKIE_SAMESITE not in {"Lax", "Strict"}
            or settings.CSRF_COOKIE_SAMESITE not in {"Lax", "Strict"}
        ):
            failures.append("HTTPS and cookie policy")
        if settings.CORS_ALLOW_ALL_ORIGINS or settings.CORS_ALLOW_CREDENTIALS:
            failures.append("CORS policy")
        if (
            not settings.SECURE_CONTENT_TYPE_NOSNIFF
            or not settings.SECURE_REFERRER_POLICY
            or settings.X_FRAME_OPTIONS != "DENY"
        ):
            failures.append("HTTP security headers")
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
                if not conn.execute(
                    "SELECT bool_and(has_table_privilege(to_regclass('accounts_apiratebucket'), privilege)) "
                    "FROM unnest(ARRAY['SELECT', 'INSERT', 'UPDATE', 'DELETE']) AS roles(privilege)"
                ).fetchone()[0]:
                    failures.append("account limiter database privileges")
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
