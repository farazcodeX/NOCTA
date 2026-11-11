# Account enforcement

Case account actions: warning, suspend, upload, publish, comment and interaction.
Each records actor, case, target, reason, creation, optional expiry and end time.
Only enforce_accounts can issue these actions. Self or staff/superuser targets
are refused: privileged account incidents require administrator recovery and
role/session revocation rather than moderator suspension. Explicit confirm=true
is required. Warnings do not restrict capabilities.

Suspend blocks login, refresh, live authenticated requests and public exposure of
the suspended owner's content. It revokes all existing AuthSessions and increments
token_version. Expiry/restoration never resurrects old tokens: login again.
Other restrictions leave unrelated authenticated reads available. Catalog actor
locks enforce interaction restrictions for catalog/playlist mutations and social
writes; upload additionally blocks creation/upload operations, publish blocks
publication, and comment blocks posting/editing comments. Upload receive/complete/
retry and worker reserve/activate recheck the current capability. Ordinary account
security operations remain available unless suspended.

GET me/restrictions/ returns only owned action identifiers, kind and timing.
GET me/content-restrictions/ returns owned content action identifiers and target
UUIDs, never reporter identity or internal reasons. Suspended active accounts can
POST review-access/ with their existing credentials for a restricted access token
usable only for these notices and appeals. It cannot refresh or access ordinary
APIs, tickets or staff functions. Deactivated accounts (including legacy resolve
suspend) require operator assistance; no disabled-account credential bypass exists.

Run manage.py expire_enforcement regularly to append expiry events and mark ended
records. Authorization expires immediately even before this command runs.
Overlapping restrictions independently remain effective; restoration ends only
the chosen action. New case required to apply the same kind again after ending.
