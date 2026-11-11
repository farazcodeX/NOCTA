# Database operations

Use PostgreSQL17 with SCRAM authentication, an internal network and protected data
volume. Production compose exposes no DB port. External databases must use verified
TLS. The development superuser is not a production runtime role.

Dedicated identities:

| Role | Responsibility | Privileges |
|---|---|---|
| Administrator | Initial provisioning/emergency operation | Protected control plane only; never web/worker |
| Migration | Own DB/schema and apply approved migrations | Separate controlled release credentials |
| Runtime | Web/worker/approved data-maintenance commands | CONNECT/USAGE, application SELECT/INSERT/UPDATE/DELETE, sequence use; no role membership, DDL, DB creation, superuser/replication/bypass privileges |
| Backup | Logical export | CONNECT/USAGE, table/sequence SELECT; no source writes/schema control |

Audit tables additionally revoke runtime UPDATE/DELETE/TRUNCATE/TRIGGER rights;
PostgreSQL append-only triggers remain. Runtime cannot disable triggers or own tables.
Backup credentials expose private records and must remain privileged secrets even
though read-only. Restoration uses the migration role on a fresh isolated target,
then administrator reapplies runtime/backup grants. Maintenance normally uses runtime
DML with explicit reviewed commands; DDL remains migration-only.

With libpq administrator bindings injected securely and PGDATABASE=postgres:

```
python scripts/provision_database.py --initialize --database nocta --migration-role nocta_migration --runtime-role nocta_runtime --backup-role nocta_backup --confirm
```

Provide the three operator-only NOCTA_*_PASSWORD bindings through protected files/
secret injection, never command arguments. Initialization refuses an existing DB or
existing role names. It does not steal ownership or reset existing data. For an
existing installation, a DBA must first review/migrate ownership and dedicated role
identity; do not automatically reassign unrelated objects. Apply release migrations
as the migration role. Run the same command without --initialize afterward to grant
current/default table/sequence privileges and revoke audit mutation rights. Re-run
`check_production.py --database` with runtime identity after every migration.

In an internal Compose deployment, run the provisioning script in a temporary
reviewed release-image control-plane container attached to PROJECT_backend, with
its protected administrator env file. Do not mount Docker control sockets into
production applications. The disposable verify_deployment.py demonstrates this
exact process without exposing a database port.

Migrations are additive, including queue/audit ordered indexes in moderation0006.
Existing records/history are preserved. Plan a maintenance window for index creation
on large tables; no claim of online lock-free index creation. Use pg_stat_activity,
lock/statement timeout policy and reviewed EXPLAIN before tuning. Current PostgreSQL
Read Committed/autocommit and short row-lock services remain. Job claims use
SKIP LOCKED; playlist/case revisions reject stale writers. Backups and upgrades must
preserve pg_trgm and existing triggers. Run approved releases once, not in every worker.

Real verify_recovery.py tests migrations under the owner, application operations
under runtime, backup under backup role, empty-target restore, and forbidden runtime
DDL/audit changes. It uses unique temporary roles/DBs and removes only its fixtures.
