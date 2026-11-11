# Milestone 6 architecture decision

Extend the existing social app and relational models, preserving UUIDs and APIs.
Private profiles remain hidden; follow is immediate for public active profiles only.
There is no followers-only access grant or private-follow approval policy in M2.
Follow does not grant track/playlist access. Do not add a second artist identity.

Social writes lock active actors and eligible public tracks, use existing uniqueness
constraints, and create activity/notifications transactionally. Fan-out-on-read feed
queries indexed actor relationships, with live public-target filtering. Notifications
are small direct transactional recipient deliveries, not a new queue/broker. Public
track/playlist publication events are explicit service calls, not generic save signals.
Existing like/comment activities remain compatible. Metrics stay validated-play-only.

Flat comments are retained; replies/forums are deferred. Canonical offsets are integer
milliseconds with a compatible seconds timestamp input/output. Hard deletion is suitable
because comments have no replies; target activity/notifications cascade. Optional
comment Idempotency-Key protects network retries. Feed page-number pagination remains
compatible; opt-in signed keyset cursors provide stable chronological continuation.
Social summary fields use batched database aggregates, never per-row count queries.
