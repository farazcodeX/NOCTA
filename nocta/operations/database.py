"""Explicit database privilege provisioning; only trusted operators call this."""

from psycopg import sql

APPEND_ONLY_TABLES = (
    "moderation_auditevent",
    "moderation_moderationaction",
    "rights_trackrightsrecord",
    "rights_uploadrightsdeclaration",
    "rights_rightsdecision",
)


def provision(connection, *, database, migration, runtime, backup, passwords=None):
    roles = [migration, runtime, backup]
    if len(set(roles)) != 3 or any(not name or len(name) > 63 for name in roles):
        raise ValueError("Three distinct nonempty role names are required")
    # Do not silently change existing owners or promote a role with unknown grants.
    for name in roles:
        row = connection.execute(
            "SELECT rolsuper,rolcreatedb,rolcreaterole,rolreplication,rolbypassrls FROM pg_roles WHERE rolname=%s",
            (name,),
        ).fetchone()
        if row and any(row):
            raise ValueError("Refusing an already privileged role")
        if not row:
            connection.execute(
                sql.SQL(
                    "CREATE ROLE {} LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS"
                ).format(sql.Identifier(name))
            )
        if passwords and passwords.get(name):
            connection.execute(
                sql.SQL("ALTER ROLE {} PASSWORD {}").format(
                    sql.Identifier(name), sql.Literal(passwords[name])
                )
            )
    owner = connection.execute(
        "SELECT pg_get_userbyid(datdba) FROM pg_database WHERE datname=%s", (database,)
    ).fetchone()
    if not owner or owner[0] != migration:
        raise ValueError("Database must already be owned by the migration role")
    connection.execute(
        sql.SQL("REVOKE ALL ON DATABASE {} FROM PUBLIC").format(sql.Identifier(database))
    )
    for role in roles:
        connection.execute(
            sql.SQL("GRANT CONNECT ON DATABASE {} TO {}").format(
                sql.Identifier(database), sql.Identifier(role)
            )
        )
    connection.execute("REVOKE ALL ON SCHEMA public FROM PUBLIC")
    connection.execute(sql.SQL("ALTER SCHEMA public OWNER TO {}").format(sql.Identifier(migration)))
    for role in [runtime, backup]:
        ident = sql.Identifier(role)
        connection.execute(sql.SQL("GRANT USAGE ON SCHEMA public TO {}").format(ident))
        connection.execute(
            sql.SQL("GRANT SELECT ON ALL TABLES IN SCHEMA public TO {}").format(ident)
        )
        sequence_privileges = sql.SQL("USAGE, SELECT") if role == runtime else sql.SQL("SELECT")
        if role == backup:
            connection.execute(
                sql.SQL("REVOKE USAGE, UPDATE ON ALL SEQUENCES IN SCHEMA public FROM {}").format(
                    ident
                )
            )
        connection.execute(
            sql.SQL("GRANT {} ON ALL SEQUENCES IN SCHEMA public TO {}").format(
                sequence_privileges, ident
            )
        )
        privileges = (
            sql.SQL("SELECT, INSERT, UPDATE, DELETE") if role == runtime else sql.SQL("SELECT")
        )
        connection.execute(
            sql.SQL(
                "ALTER DEFAULT PRIVILEGES FOR ROLE {} IN SCHEMA public GRANT {} ON TABLES TO {}"
            ).format(sql.Identifier(migration), privileges, ident)
        )
        connection.execute(
            sql.SQL(
                "ALTER DEFAULT PRIVILEGES FOR ROLE {} IN SCHEMA public GRANT {} ON SEQUENCES TO {}"
            ).format(sql.Identifier(migration), sequence_privileges, ident)
        )
    connection.execute(
        sql.SQL("GRANT INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO {}").format(
            sql.Identifier(runtime)
        )
    )
    # Audit history must not depend solely on trigger ownership assumptions.
    for table in APPEND_ONLY_TABLES:
        if connection.execute("SELECT to_regclass(%s)", ("public." + table,)).fetchone()[0]:
            connection.execute(
                sql.SQL(
                    "REVOKE UPDATE, DELETE, TRUNCATE, REFERENCES, TRIGGER ON {} FROM {}"
                ).format(sql.Identifier(table), sql.Identifier(runtime))
            )


def check_runtime(connection):
    row = connection.execute(
        "SELECT rolsuper,rolcreatedb,rolcreaterole,rolreplication,rolbypassrls FROM pg_roles WHERE rolname=current_user"
    ).fetchone()
    if connection.execute(
        "SELECT EXISTS (SELECT 1 FROM pg_auth_members WHERE member=(SELECT oid FROM pg_roles WHERE rolname=current_user))"
    ).fetchone()[0]:
        raise ValueError("Runtime role must not inherit other roles")
    if any(row):
        raise ValueError("Runtime role has privileged role attributes")
    if connection.execute(
        "SELECT has_database_privilege(current_database(),'CREATE') OR has_schema_privilege('public','CREATE')"
    ).fetchone()[0]:
        raise ValueError("Runtime role must not create schemas or tables")
    if connection.execute(
        "SELECT EXISTS (SELECT 1 FROM pg_tables WHERE schemaname='public' AND tableowner=current_user)"
    ).fetchone()[0]:
        raise ValueError("Runtime role must not own application tables")
    for table in APPEND_ONLY_TABLES:
        for privilege in ["UPDATE", "DELETE", "TRUNCATE", "TRIGGER"]:
            if connection.execute(
                "SELECT has_table_privilege(%s,%s)", (table, privilege)
            ).fetchone()[0]:
                raise ValueError("Runtime role can alter audit history")
    return True
