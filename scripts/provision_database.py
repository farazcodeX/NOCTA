"""Run explicitly as database administrator after migration; never from web startup."""

import argparse
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import psycopg
from nocta.operations.database import provision
from psycopg import sql


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--database", required=True)
    parser.add_argument("--migration-role", required=True)
    parser.add_argument("--runtime-role", required=True)
    parser.add_argument("--backup-role", required=True)
    parser.add_argument("--confirm", action="store_true")
    parser.add_argument("--initialize", action="store_true")
    args = parser.parse_args()
    if not args.confirm:
        parser.error("Explicit --confirm is required")
    try:
        if args.initialize:
            with psycopg.connect(autocommit=True) as admin:
                if admin.execute(
                    "SELECT 1 FROM pg_database WHERE datname=%s", (args.database,)
                ).fetchone():
                    raise ValueError("Initialization refuses an existing database")
                for role, variable in [
                    (args.migration_role, "NOCTA_MIGRATION_PASSWORD"),
                    (args.runtime_role, "NOCTA_RUNTIME_PASSWORD"),
                    (args.backup_role, "NOCTA_BACKUP_PASSWORD"),
                ]:
                    password = os.getenv(variable)
                    if (
                        not password
                        or admin.execute(
                            "SELECT 1 FROM pg_roles WHERE rolname=%s", (role,)
                        ).fetchone()
                    ):
                        raise ValueError(
                            "Initialization requires new dedicated roles and supplied passwords"
                        )
                with admin.transaction():
                    for role, variable in [
                        (args.migration_role, "NOCTA_MIGRATION_PASSWORD"),
                        (args.runtime_role, "NOCTA_RUNTIME_PASSWORD"),
                        (args.backup_role, "NOCTA_BACKUP_PASSWORD"),
                    ]:
                        admin.execute(
                            sql.SQL(
                                "CREATE ROLE {} LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS PASSWORD {}"
                            ).format(sql.Identifier(role), sql.Literal(os.environ[variable]))
                        )
                admin.execute(
                    sql.SQL("CREATE DATABASE {} OWNER {}").format(
                        sql.Identifier(args.database), sql.Identifier(args.migration_role)
                    )
                )
        # libpq PG* variables select administrator identity; no secrets in arguments.
        with psycopg.connect(dbname=args.database) as connection:
            provision(
                connection,
                database=args.database,
                migration=args.migration_role,
                runtime=args.runtime_role,
                backup=args.backup_role,
                passwords={
                    args.migration_role: os.getenv("NOCTA_MIGRATION_PASSWORD"),
                    args.runtime_role: os.getenv("NOCTA_RUNTIME_PASSWORD"),
                    args.backup_role: os.getenv("NOCTA_BACKUP_PASSWORD"),
                },
            )
    except (psycopg.Error, ValueError):
        print(
            "Database provisioning failed; inspect role ownership and protected administrator configuration.",
            file=sys.stderr,
        )
        return 1
    print("Database grants applied; verify using the runtime credentials before serving traffic.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
