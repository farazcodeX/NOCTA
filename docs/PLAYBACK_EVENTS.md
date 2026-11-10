# Qualified playback attempts

This is a minimal, opt-in engagement foundation, not listening history, billing or
proof that a human listened. Anonymous streams remain supported but do not count.
Only publicly discoverable tracks can initiate or complete a counted attempt.

1. POST a track playback-session using an active JWT/AuthSession. Server fixes user,
track, active version, duration and a2hour expiry. An account can start at most60
sessions/hour (configurable hard row-locked limit), in addition to the120/hour
shared event throttle.
2. GET the actual authorized stream with `playback_session=UUID`. The normal M4
track/session/ticket/range/file checks run first. Only a matching user/AuthSession,
track and media version can set delivered_at, once. HEAD, malformed/416 ranges,
missing files and ticket creation do not set it. Nginx handoff is an authorized
attempt, not proof the client received/read all bytes.
3. Submit finite seconds to complete. Server requires elapsed time from handoff and
reported progress >= min(30seconds,max(0.1seconds,half original duration)); progress
must be <=duration+2 and <=elapsed+2. Expired/revoked/wrong-session attempts fail.
4. Accept at most one credit per account/track/UTCday and200 credited tracks/day
(configurable). Account row locks plus unique(user,track,day) prevent concurrent
replay. A completed session returns credited:false on replay; another session for
the same track/day also returns false. Track/day aggregate increments atomically
in the same transaction as a new credit. Ordinary users cannot write counters.

PlaybackSession stores no access/refresh/ticket credentials, IP address or device
fingerprint. PlayCredit stores user/track/day for deduplication; deleting a user
sets the credit user null, preserving anonymous aggregate history until expiry.
Sessions cascade with user/auth-session/track deletion. Track deletion cascades all
metrics. Daily statistics retain no listener identifier. Deactivation hides that
creator's music at query time, without rewriting historical counters.

Schedule `python manage.py cleanup_discovery --dry-run`, then daily
`cleanup_discovery`. It removes expired attempts and credit/stat rows older than
NOCTA_METRIC_RETENTION_DAYS (default90,30–365). It does not delete current-day
credits. Synchronous counters need no separate queue or eventual aggregation job.
Database constraints, account locks and transactional updates make retries safe.
Historical anonymous stats cannot be rebuilt from identities already deleted;
back up database metadata together. No claim of externally audited statistics.

Bots can wait, request bytes and report plausible progress; multiple accounts can
still manipulate rankings. Rate/day caps limit an account's influence, not a
Sybil-proof system. No invasive fingerprinting is used. These metrics must not be
presented as exact human listeners or royalty-eligible plays. Future abuse analysis
requires a separate product/privacy decision. No social or personalized feature
is added in this milestone.
