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

## M47 upgrade

Before scheduling validation on an existing database, run these read-only
checks using the migration role on an appropriate target. They return counts
without exposing account IDs or private storage keys.

```sql
SELECT count(*) AS upload_owner_mismatches
FROM audio_uploadsession AS upload
JOIN catalog_track AS track ON track.id = upload.track_id
WHERE upload.user_id <> track.owner_id;

SELECT count(*) AS upload_version_track_mismatches
FROM audio_uploadsession AS upload
JOIN audio_mediaversion AS version ON version.id = upload.version_id
WHERE upload.track_id <> version.track_id;

SELECT count(*) AS active_version_track_mismatches
FROM audio_audioasset AS asset
JOIN audio_mediaversion AS version ON version.id = asset.active_version_id
WHERE asset.track_id <> version.track_id;
```

Investigate nonzero counts with the data owner before validating. The
migrations never reassign, delete, or backfill those rows.

- `audio.0004` builds two composite unique indexes concurrently outside a
  transaction. `accounts.0005` builds the identity lookup indexes the same way.
- `audio.0005` adds three deferred foreign keys using `NOT VALID`. This checks
  new writes at commit without first scanning stored rows.
- `audio.0006` scans existing rows to validate all three constraints. A bad
  relationship aborts the validation migration and leaves the prior constraints
  in place. Both constraint migrations use a five-second lock acquisition
  timeout. Validation can still take time after acquiring its locks.

After an interrupted concurrent index build, compare the affected migration
record with the expected index definitions (`pg_get_indexdef`) and validity
(`pg_index.indisvalid`) before retrying. If a failed build or a partially
applied unrecorded migration left an index behind, the migration owner should
review its identity and dependencies. Drop only the affected migration's
verified, unused index with `DROP INDEX CONCURRENTLY` before rerunning where
a rebuild is required. Never drop an index that backs an installed foreign key.
After the migration, confirm that all four indexes are valid and all three
foreign keys are validated and initially deferred.
