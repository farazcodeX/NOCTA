# Observability

Public /health/live/ is process-only; /health/ and /health/ready/ check DB and, for
ready, private media permissions. They return generic no-store status without topology
or authentication/throttle dependence. They do not certify migrations, cache health,
backup validity or a worker. Container-local healthcheck supplies the trusted scheme/
host only to the unexposed loopback API. Public ingress remains HTTPS-only.

Private `python manage.py operations_status` emits aggregate JSON; --check exits
nonzero on alert conditions. No public detailed metrics endpoint exists. It includes
job counts/queue age/expired leases, worker heartbeat, free bytes/percent, upload
volume, moderation/copyright backlog, active account actions, quota exhaustion,
play-statistics row count and last verified backup status/age. No usernames, emails,
claimant text, tokens, media keys or high-cardinality user labels. A dependency failure
emits only dependencies_unavailable and nonzero status.

NOCTA_ALERT_* thresholds are configurable. Defaults:1GiB/20% disk free, queue300s,
worker1200s, five failed jobs,100 open cases, backup90000s. These are initial response
thresholds, not SLOs. Heartbeat may be absent during a long single decode; consider
job/lease state together. Failure counts include historical failed jobs until reviewed;
do not delete evidence to clear an alert. Backup status is successful completion,
not proof of off-host replication or a full restore drill.

Safe app request JSON supplies generated request_id, static resolver operation,
method/status/duration; it excludes URLs, query strings, credentials, request bodies
and raw exceptions. Use operation+status for authentication/stream denial and429/error
rates, and duration histograms for latency. Nginx access JSON supplies only status,
upstream status, method, seconds and correlated upstream ID. No raw error logs or
query strings. Preserve access controls and retention on all log aggregation.

A protected timer/agent may consume command exits/JSON and send alerts to the
adopted destination. No provider/account/escalation destination was supplied or
configured; alerts are not live. The release checklist assigns an operations owner.
See OPERATIONS_RUNBOOK.md for response actions.
