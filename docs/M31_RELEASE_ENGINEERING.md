# M31 release engineering

The supported repository topology is single-host Docker Compose. Nginx terminates TLS and serves static and authorized internal media reads. Gunicorn runs web, `process_audio` runs the media worker, the optional email profile runs `process_email --require-release`, and PostgreSQL stays on the internal network. The one-shot `release` service runs the existing bootstrap, static collection and moderation role initialization with a separate migration identity. Web and workers use restricted credentials and the same immutable application image. See [production deployment](PRODUCTION_DEPLOYMENT.md) and [database roles](DATABASE_OPERATIONS.md).

## Prepare and record the release

1. Record the full source commit, immutable image digest, Compose files and protected configuration revision, Postgres major, pending migration plan, operator and previous image digest. Retain the previous image and matching static artifacts/config. Rebuilding an older source checkout is insufficient to reproduce the exact image.
2. Review `python manage.py migrate --plan` through the release profile before application, using a sanctioned database and migration identity. Inspect every pending migration against the installed schema, including locks, reversibility and data changes. M31 ships no migrations relative to M30.16. A host behind the baseline may still have pending migrations and needs its own review. This sprint establishes no web/worker overlap compatibility across unknown schema or release versions.
3. Validate the approved manifest and settings without dumping secrets. Schedule a maintenance window, freeze ingress and pause scheduled and manual writers, including media cleanup and reconciliation. Use the coordinated DB/media recovery point procedure with matching image and configuration evidence. Follow the [backup runbook](M31_BACKUP_RESTORE_RUNBOOK.md).

The examples below use Bash on the authorized control plane. Set `NOCTA_DEPLOYMENT_ENV_FILE` to the reviewed private env-file path and run from the matching release checkout. The AppArmor overlay assumes the approved host policy is loaded. Include the email profile only when its separate SMTP egress and private configuration gates have passed.

```bash
dc=(docker compose --env-file "${NOCTA_DEPLOYMENT_ENV_FILE:?set private deployment env path}"
    -f deploy/compose.production.yaml -f deploy/compose.apparmor.yaml)
"${dc[@]}" config --quiet
"${dc[@]}" --profile release run --rm --no-deps release python manage.py migrate --plan
"${dc[@]}" --profile email ps --all
```

## Stop the old worker generation

Record every worker container ID and immutable image ID, including one-off containers and standalone consumers outside the Compose service. On each selected ID, use `docker inspect --format '{{.Id}} {{.Image}} {{.State.Status}} {{.State.ExitCode}} {{.State.OOMKilled}}' "$worker_id"`. Use the control-plane process inventory for consumers outside Docker. A source tag, queue count or cache heartbeat alone cannot establish process identity or exit.

**M30.7 and older workers must never overlap across the corrected lock-order boundary.** Apply the same stop-before-start gate in both release and rollback directions.

- For a deployed image with M31 drain support, `"${dc[@]}" stop worker` sends SIGTERM through the container init. The worker exits after its current `process_one()` cycle and leaves queued work for the next instance. A claim already entering the cycle as the signal arrives may finish with that cycle. The Compose grace is 15 minutes, aligned with the existing lease interval. It allows for decoder and application work but does not extend a lease or guarantee completion of blocked I/O.
- For an older image without a cooperative drain, keep ingress and upstream job producers frozen. Wait for active work to settle and review scheduled retries and claimable leases using private status and the host process view. Treat traffic, an unresolved live claim, or inability to observe idle as a stop gate. Arrange an operator-approved interruption only if necessary. Increasing the Compose grace on the control plane does not give an old executable a SIGTERM handler.
- If graceful exit exceeds the window or a worker is killed, keep the new worker stopped while confirming the old container and its children exited. Record exit and OOM status and inspect active leases, decoder failures and storage reconciliation privately. Normal expiry and lease fencing govern recovery. Do not expire leases manually, clear job state, rewrite media pointers, or remove scratch as part of rollout. An unknown or unreconciled state requires operator review before continuing.
- Stop web and the optional email worker in the same write-maintenance window. Email has its own drain and uncertain-handoff rules. Confirm old writer containers are stopped and external writers remain paused. The coordinated backup helper restarts only previously running writers. If using the helper, use the still-frozen maintenance window to re-stop any restarted writers and confirm again before changing the release. Alternatively, follow the manual quiesced backup procedure while writers remain stopped.

## Apply and validate

After old writers are confirmed absent, the backup is verified and the migration plan is approved, use the new immutable image configuration. Run the release service once, reapply restricted grants as documented, and start matching web and audio services with ingress still frozen.

```bash
"${dc[@]}" --profile release run --rm release
"${dc[@]}" up -d --wait web worker nginx
"${dc[@]}" exec -T web python scripts/check_production.py --database
"${dc[@]}" exec -T web python scripts/healthcheck.py
worker_id=$("${dc[@]}" ps -q worker)
python scripts/deployment_preflight.py --worker "$worker_id"
"${dc[@]}" exec -T web python manage.py reconcile_media
"${dc[@]}" exec -T web python manage.py operations_status --check
```

Start `email-worker` with `"${dc[@]}" --profile email up -d --wait email-worker` only when SMTP policy is approved. Use `"${dc[@]}" exec -T email-worker python manage.py process_email --health` with that service active. Account for an intentionally disabled email worker when interpreting existing email alerts.

Through restricted ingress, use an approved synthetic upload to verify queued, processing and ready transitions, waveform and authorized playback, including Range handling. Check that the newly identified audio worker is the only consumer, and watch queue age, leases, failures, storage health and web readiness. A fresh heartbeat alone does not verify processing. Complete the agreed observation window and confirm the alert routing and backup owner before reopening public ingress. No commands above were run against production during M31.

## Rollback decision

Freeze ingress for readiness failures, rollout overlap, loss of storage/DB access, persistent queue degradation, failed synthetic media checks, or resource policy failure. Stop and verify exit of the new worker generation before restarting a previous version. Retain current artifacts and evidence. If the installed schema and data remain compatible, pin the previous release and restore its matching configuration/static artifact. Repeat checks before admitting traffic. If compatibility is uncertain, prefer a reviewed forward fix or restore to a separate database and media root using the [disaster recovery guide](DISASTER_RECOVERY.md), including session invalidation and explicit cutover. A restored recovery point can omit later accepted writes. Reverse migrations or overwriting a live storage target require separate evidence and approval.

## Go / No-Go

Every applicable gate needs affirmative evidence from the authorized operator.

| Gate | Go evidence |
| --- | --- |
| Artifact and migrations | Reviewed immutable image and previous image retained. Actual migration plan, grants and compatibility reviewed for the installed schema. |
| Coordinated recovery | Approved retention/key custody, verified encrypted copy and representative isolated restore from matching DB/media state. |
| Worker runtime | Strict host verification shows effective CPU, memory and PID control and the required namespace, Seccomp and AppArmor restrictions through a real job. |
| Handoff | Maintenance controls verified, complete old-generation exit, one new generation and successful synthetic job processing. |
| Application and storage | Private readiness, actual ingress/TLS, expected playback authorization and capacity verified. |
| Observation and rollback | Existing operational signals reach a named responder, an observation window is agreed, and rollback has an approved compatible target or confirmed restore path. |

Any missing required evidence is No-Go. Local test results alone do not satisfy host enforcement or deployment gates.
