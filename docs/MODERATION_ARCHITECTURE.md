# Moderation architecture (Milestone 7)

The existing Django moderation application owns separate Report, Case,
CopyrightComplaint, ContentRestriction, AccountEnforcement, Appeal, Evidence and
AuditEvent entities. Existing Report and ModerationAction UUIDs/history survive.
Explicit nullable foreign keys and exactly-one-target constraints cover tracks,
playlists, accounts, comments and reposts. No arbitrary model names or SQL targets
are accepted. Reports and allegations do not themselves apply restrictions.

Service methods authorize Django permissions, run transactionally, lock the case,
compare its revision and append audit events with the mutation. Repeated report
submission is serialized on the reporter; copyright intake uses claimant/key
uniqueness. Each case permits one action of each kind. New actions after an ended
action require a new case: history is never overwritten. Case-related reports can
be explicitly linked only when target and category match. Their original cases
and audit provenance remain.

Read-time policy is in apps/moderation/policy.py. Catalog, discovery, social and
media use live predicates before pagination/serialization. No rendered result
cache or background invalidation controls authorization. Restriction time is
checked on every query. An appeal is a request for review, not a stay of enforcement.

No microservice, scheduler, external queue, fingerprinting, frontend or automatic
copyright judgment is added. The existing PostgreSQL audio queue is retained.
