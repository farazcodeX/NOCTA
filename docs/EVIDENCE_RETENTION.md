# Evidence lifecycle and launch policy gate

Reports/copyright intake create cases and snapshot target/owner metadata. Track
holds reference existing MediaVersion rows (original/playback keys/checksums/state,
upload/processing relationships); comment/repost/profile cases preserve their explicit
foreign keys and bounded metadata. The existing private store contains the bytes;
there is no public evidence URL or raw-media review API. Metadata access requires
read_audit in read-only Admin; copyright claimant data requires review_copyright and
MFA. Ordinary reporters/owners see only their own report/status/action notices.

Held versions are excluded from retirement, so original/superseded bytes remain
referenced during garbage collection. Track/audio user deletion checks holds;
referenced comments/reposts cannot be destructively removed. Replacement may retain
earlier evidence while a new valid version becomes active. Case resolution,
restriction expiry, restoration and appeal outcomes do not silently delete holds,
records or evidence. Backups include both DB references and protected media.

The default is conservative indefinite preservation, not a legally approved period.
It creates storage growth, private-data exposure and erasure obligations. Monitor
capacity, restrict shell/DB/backup access, and document access review. Audit events
protect decisions; HTTP metadata access has correlation logs, not a claim of a
complete independently notarized evidence chain or every filesystem read being audited.

Before launch, legal and operations must approve jurisdiction, complaint wording,
identity/authority checks, secure claimant contact/additional-information channel,
response/escalation deadlines, internal appeal versus statutory counter-notice,
evidence-access roles, retention periods, erasure exceptions, release authorization,
secure deletion method and audit/backup-retention implications. Assign an accountable
legal owner and trained operations owner. No real contact provider/policy was supplied.

Workflow: receive private formal complaint → trained permitted reviewer validates and
requests information through an approved secure channel → explicit decision → separately
authorized restriction → notify through adopted own-status/notices/approved contact
policy → independent eligible internal review → restoration if authorized. Releasing
holds requires the externally approved rules and a separately reviewed implementation.
This task does not invent a retention period, auto-release API, permanent purge or
jurisdiction-specific counter-notice. That is an explicit launch blocker, not a missing
cron command to be improvised by a future operator.
