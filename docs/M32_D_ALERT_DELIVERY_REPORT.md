# M32-D alert delivery report

**PARTIAL**

No configured operations transport, persistent alert state or approved isolated receiver was present. No notification was sent. Receipt, deduplication, recovery, target ingress and runtime grants remain unverified. The [acceptance procedure](M32_D_ALERT_DELIVERY.md) specifies controls and receipt evidence.

On one freshly migrated disposable PostgreSQL 17.12 database, the existing `operations_status --check` returned the synthetic `backup_unverified` condition and status 1 on both calls. With the test local cache it executed 17 SELECTs in 56.51 ms. With the production database cache configuration substituted it executed 19 SELECTs, including two cache reads, in 24.12 ms. Each is a single small snapshot on an already-open connection. The figures establish query count only and do not compare cache throughput or establish production capacity.

From the new worktree, `bash ../evidence/measure-poll.sh` invoked `/workspace/NOCTA/.venv/bin/python manage.py migrate --noinput`, `/workspace/NOCTA/.venv/bin/python manage.py createcachetable nocta_cache` and `/workspace/NOCTA/.venv/bin/python - <../evidence/poll.py`. Harness and teardown exited zero. The container, its volume and the temporary directory were independently confirmed absent. No pytest suite was rerun for the documentation-only change.
