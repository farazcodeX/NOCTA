# PostgreSQL data design

This is a logical blueprint, not a migration. **E** = exists at baseline `afbb253`; **P** = proposed extension; **L** = later. Preserve existing UUIDs and names unless a separately reviewed data migration justifies change. Existing abstract `Entity` supplies UUID primary key and created/updated timestamps; User instead inherits Django auth timestamps. Store UTC, serialize ISO 8601, use bigint for bytes, and never store media blobs or credentials in PostgreSQL.

## Entities, constraints and access paths

| Entity / stage | Fields and responsibility | Relationships / integrity | Important indexes and changes |
|---|---|---|---|
| User E | UUID, username, unique email, password hash, biography <=2000, avatar key, private, verified, is_active/staff, token_version, quota_bytes, used_bytes | Lower(username) and Lower(email) unique; used_bytes <= quota_bytes; Django auth/group tables retained | Existing uniqueness and auth indexes; P explicit nonnegative accounting constraints if future mutations bypass positive-field validation |
| AccountChallenge E | digest unique (SHA-256), purpose verify/reset, expiry, consumed | FK User CASCADE; digest only, never raw challenge | P index (user,purpose,expires_at) for expiry/revocation cleanup |
| UserProfile not separate | Profile data currently on User; keep it there initially | Public serializer excludes email and quota; privacy is policy, not a second auth identity | L split one-to-one profile only for independently managed artist metadata |
| Track E | UUID, owner, title <=200, description <=10000, genre string <=80, JSON tags, artwork key, visibility private/public, draft/published, taken_down, deleted | Owner FK CASCADE; artists M2M User; owner controls edits; credits do not grant access | E (visibility,status,created_at DESC), genre and FK indexes; P (owner,created_at DESC,id), partial public-feed index after EXPLAIN |
| TrackCredit P | track, user (optional), display_name, role, position, accepted_at | Replaces implicit artists join only after migration; unique(track,user,role) for linked users, separate stable identity for unclaimed artists; CHECK linked user or nonempty display name | (track,position); attribution must not create edit permission; preserve original artists in backfill |
| Genre / Tag L | canonical slug unique, display name; TrackTag unique(track,tag) | Current genre string and JSON tags remain initial representation; normalize only with explicit canonicalization/backfill policy | Existing JSON containment needs P GIN(tags) when justified; proposed normalized join indexes support reverse filtering |
| AudioAsset E | one-to-one Track, original/playback keys, original_bytes, reserved_bytes, duration, codec, sample_rate, peaks JSON, queued/processing/ready/failed | Track CASCADE; private keys only; one current audio source per track | P checks duration>0, byte values nonnegative, reserved>=original; current enum choices need DB checks for writes outside ORM |
| AudioRendition L | asset, profile/version, key, checksum, bytes, duration, codec | unique(asset,profile,version), immutable object key; introduced for multi-format/reprocessing | (asset,profile,version); do not overwrite ready rendition until replacement verified |
| ProcessingJob E | one-to-one asset, state, attempts, lease_until, lease_token, safe error code | Asset CASCADE; at most one claimant may commit via token comparison | E state index; P (state,created_at,id) and partial expired-lease index after queue profiling; P available_at for backoff |
| StorageGarbage E | unique key for deferred deletion | No FK: row must survive asset deletion; deletion retry must be idempotent | P created_at/attempts/available_at for oldest-first retry and alerting |
| UploadSession P | owner, track, opaque staging key, expected_bytes, checksum, expires_at, reserved_bytes, state, idempotency_key | FK User/Track; unique(owner,idempotency_key); CHECK bytes/expiry; unique final asset attachment; session owner must own track | (state,expires_at); scheduled abort releases reservation exactly once |
| Playlist E | owner, title, description, artwork, visibility, collaborators M2M, revision, taken_down, deleted | Owner controls metadata/collaborators; collaborator edits items only; Track visibility remains independent | P (owner,created_at DESC,id); avoid extra M2M indexes until query plans justify them |
| PlaylistItem E | playlist, track, position (zero-based) | CASCADE FKs; unique(playlist,track), unique(playlist,position); transaction locks playlist, checks revision, replaces order | Unique indexes support order lookup; P DB CHECK position>=0; serializer max 1000 items |
| Like / Repost E | user, track | unique(user,track), CASCADE; association grants no content access | FK/unique indexes; P (user,created_at DESC,id) for saved-library reads |
| Follow E | follower, followee | unique pair, CHECK follower != followee, CASCADE; no private follow requests initially | Reverse FK index; P follower/date index only if date-ordered product view added |
| Comment E | user, track, body<=2000, optional timestamp seconds | CASCADE; CHECK timestamp null or >=0; service validates finite and <=duration | P (track,created_at,id); duration upper bound is cross-row service validation, not a SQL CHECK |
| Activity E | actor, track, kind (like/repost/comment) | CASCADE; feed projection, not authoritative social relation; always visibility-filtered | E (actor,created_at DESC); P source event identity unique if rebuilt asynchronously |
| ListeningEvent L | UUID event_id, track, nullable listener, session pseudonym, occurred_at, seconds_listened, source | unique event_id, positive bounded seconds; ingestion requires authorized playback and abuse filtering | (track,occurred_at); partition only at measured volume; purge raw events per retention decision |
| Notification P/full platform | recipient, actor nullable, event type, resource reference, event_key, read_at, created_at | unique(recipient,event_key); no private title/body snapshot without revalidation; source removal must not leak hidden content | (recipient,read_at,created_at DESC,id); 90-day retention proposal, not policy |
| OutboxEvent P/full platform | event_id, kind, aggregate_id, payload version, created_at, available_at, attempts, delivered_at | Written in domain transaction; consumer dedup key = event_id+recipient; bounded payload without secrets | Partial pending index; delivery is at least once, not exactly once |
| Report E | reporter, exactly one of track/playlist/account, abuse/copyright/other, details, contact/rights statement, status | PROTECT FKs; DB CHECK exactly one target; copyright fields validated by service; access reporter or staff only | P (status,created_at,id) for moderation queue; evidence retention may prevent account deletion |
| ModerationAction E | report, staff, action, note | PROTECT; append-only policy; staff identity and note mandatory | P (report,created_at); model currently permits updates via ORM, so enforce restricted admin/service/database permissions later |

Django automatically indexes ordinary foreign keys; do not duplicate them. Proposed CHECKs must be verified against existing data before `VALIDATE CONSTRAINT`. User-supplied sort/filter fields are allowlisted. Title/body length declarations and model choices do not replace validation of raw SQL writes. Keep indexed public/owner paths separate where OR visibility queries become expensive.

## Logical ER diagram

Existing and proposed entities share this diagram; the suffixes `_P` and `_L` explicitly denote nonexisting tables. Implicit M2M artists/collaborators are shown as relations, not new baseline models.

```mermaid
erDiagram
    USER ||--o{ TRACK : owns
    USER }o--o{ TRACK : credited_existing
    USER ||--o{ ACCOUNT_CHALLENGE : receives
    USER ||--o{ PLAYLIST : owns
    USER }o--o{ PLAYLIST : collaborates
    TRACK ||--o| AUDIO_ASSET : has
    AUDIO_ASSET ||--o| PROCESSING_JOB : schedules
    AUDIO_ASSET ||--o{ AUDIO_RENDITION_L : derives
    USER ||--o{ UPLOAD_SESSION_P : initiates
    TRACK ||--o{ UPLOAD_SESSION_P : stages
    TRACK ||--o{ TRACK_CREDIT_P : credits
    USER o|--o{ TRACK_CREDIT_P : links
    GENRE_L o|--o{ TRACK : classifies_future
    TRACK ||--o{ TRACK_TAG_L : categorizes_future
    TAG_L ||--o{ TRACK_TAG_L : labels
    PLAYLIST ||--o{ PLAYLIST_ITEM : orders
    TRACK ||--o{ PLAYLIST_ITEM : included
    USER ||--o{ LIKE : likes
    TRACK ||--o{ LIKE : receives
    USER ||--o{ REPOST : reposts
    TRACK ||--o{ REPOST : receives
    USER ||--o{ FOLLOW : follower
    USER ||--o{ FOLLOW : followee
    USER ||--o{ COMMENT : writes
    TRACK ||--o{ COMMENT : receives
    USER ||--o{ ACTIVITY : emits
    TRACK ||--o{ ACTIVITY : references
    USER o|--o{ LISTENING_EVENT_L : listens
    TRACK ||--o{ LISTENING_EVENT_L : measured
    USER ||--o{ NOTIFICATION_P : receives
    OUTBOX_EVENT_P ||--o{ NOTIFICATION_P : deduplicates
    USER ||--o{ REPORT : files
    TRACK o|--o{ REPORT : target
    PLAYLIST o|--o{ REPORT : target
    USER o|--o{ REPORT : account_target
    REPORT ||--o{ MODERATION_ACTION : audited_by
    USER ||--o{ MODERATION_ACTION : staff_actor
    STORAGE_GARBAGE {
        uuid id PK
        string key UK
        datetime created_at
    }
```

The three report-target relations are an exclusive OR, not three simultaneous targets. StorageGarbage deliberately has no parent relation.

## Invariants and transition design

- **Publication:** draft→published only when verified owner and current audio ready; published→draft/private is allowed. Asset readiness and publication are separate state machines. Takedown suppresses playback regardless of owner access; owner may retain limited metadata access for appeal. Current code lacks the readiness gate; do not claim it exists.
- **Quota:** lock User before creating/replacing asset; `used_bytes` is reservations, not a cached SUM. Current reservation includes original + estimated derivative + headroom. Release exactly once when asset is deleted; storage cleanup can lag. Proposed session reservation must not be double-counted when converted to AudioAsset. Reconcile against storage and prevent arithmetic underflow.
- **Ordering:** lock Playlist, compare revision, reject stale revision 409, replace membership in one atomic transaction, then increment revision. Deleted or newly private tracks are filtered at read time; playlist membership does not publish them.
- **Duplication:** unique indexes protect identities, social edges, playlist membership, asset ownership and challenge digests under concurrent requests. Return a documented validation/conflict error rather than a raw IntegrityError.
- **Deletion:** current tracks/playlists soft-delete; audio deletion queues physical cleanup. User hard deletion CASCADE can conflict with reports' PROTECT. Define erasure/anonymization service and retention before enabling account purge. Do not hard-delete legal evidence ad hoc.
- **Credits:** linked artists need not own an upload. Existing artists M2M has no role or acceptance state; unclaimed names and anti-impersonation require TrackCredit and a claim flow later.

## Migration sequencing

Retain current fields first. Add nullable metadata/check constraints and indexes in reviewed migrations, backfill in bounded batches, validate, then tighten nullability. Convert tags/credits using dual-read compatibility with counts and rollback checkpoints. Build large indexes concurrently in non-atomic migrations when necessary. Database/media reconciliation and restore drills must validate foreign keys, reservation totals, ready assets and legal evidence together; no migration is executed by Milestone 0.

## Milestone 2 implemented addition

`accounts.AuthSession` is now implemented by additive migration0002_authsession: UUID PK, User FK/CASCADE, token_version snapshot, refresh jti SHA-256 digest, created_at/updated_at, last_used_at, absolute expires_at and nullable revoked_at. Index `(user,-created_at)` and CHECK expires_at>created_at. No User field/history changes or migration reset. Session contains no raw JWT, password, IP or device fingerprint. Access/refresh check owned active session; User→Session row locks serialize refresh/logout. Existing AccountChallenge columns are unchanged; resend invalidation and consistent User→Challenge locks are service-level changes. See [authentication](AUTHENTICATION.md) for lifecycle and retention limits.

## Milestone 3 implemented catalog update

Migration `catalog.0003_track_published_at_and_more` adds nullable read-only Track.published_at, owner/date/id indexes for Track and Playlist, nonempty-title CHECKs, public/private visibility CHECKs and draft/published Track status CHECK. Existing published rows receive created_at as an explicitly approximate historical publication date. No user/session/genre/tag/artist/collaborator/membership state is rewritten. Fresh API publication records the first actual transition timestamp and retains it across unpublication.

No new identity, Genre, Tag, Artist, credit-role or collaborator-role table was necessary. Existing artists and collaborators M2M joins and PlaylistItem remain normalized relationships; genre and bounded simple tag JSON are retained per initial blueprint. Role-bearing/unclaimed artist claims and editorial taxonomy remain later decisions. Public serializer/filter policy hides non-owner private/inactive artist credits.

PlaylistItem existing FK/unique/nonnegative constraints are retained. Membership edits preserve surviving UUIDs/addition dates, replace/compact positions under actor→sorted tracks→sorted playlists locks and revision checks. Track soft deletion removes memberships and compacts positions in place while incrementing revisions; no surviving track FK is reinserted in that path. PostgreSQL FOR NO KEY UPDATE is used because these services do not mutate primary keys, allowing deferred FK existence checks without the cross-owner lock cycle found in concurrency testing. Hard purge/account erasure outside these APIs needs its own retention/concurrency design.

Readiness is an atomic service check on the existing AudioAsset.state, not a cross-table CHECK or file validator. Read-time public querysets independently require ready assets; legacy inconsistent rows remain owner-inspectable but hidden publicly. Full behavior and limits: [tracks/library](TRACKS_AND_LIBRARY.md), [playlists](PLAYLISTS.md).

## Milestone 4 media schema (implemented)

Migration audio0003 preserves historical migrations, existing AudioAsset identity and accounts/catalog relationships. MediaVersion belongs to Track, holds immutable original/rendition identifiers, source/output checksums, validated metadata, waveform/profile and its reservation/usage ledger. AudioAsset.active_version is a nullable SET_NULL pointer; the existing ready state/fields remain compatible. ProcessingJob.version is one-to-one; legacy asset is now optional for replacement jobs; available_at supports backoff. UploadSession belongs to User/Track and optionally one version; unique(user,idempotency_key), positive size, conditional unique pending upload per track and expiry/state index enforce coordination. Track/version creation index supports version inspection.

The data migration backfills every legacy AudioAsset into a version, links ready active pointers and existing jobs, and preserves keys, state, metadata and charged bytes. Unknown historical checksums are left blank, never fabricated. No account/quota/session/playlist data is rewritten. The reverse data operation is intentionally a no-op; use a backup for operational rollback after new versions exist. See the M4 report for the representative PostgreSQL upgrade verification.

## Milestone 5 implementation update

M5 adds discovery PlaybackSession (live AuthSession/track/version binding), PlayCredit (unique user/track/day, user SET_NULL), and TrackDailyStats (unique track/day counter). Playlist gains nullable first-public published_at; historical dates remain unknown/null. Functional GIN FTS/trigram indexes cover tracks/playlists/public profiles, JSONB tags and publication ordering. pg_trgm requires extension-creation privilege for the migration role; provision it before migration when the application role lacks that permission. Historical migrations are retained. See SEARCH_ARCHITECTURE.md and PLAYBACK_EVENTS.md for indexing, transactions and retention.

## Milestone 6 implementation update

M6 extends the existing social models additively: Activity explicit playlist/comment links and unique source_key; exactly-one track/playlist constraint; Comment canonical offset_ms and optional actor/idempotency uniqueness; Notification recipient/actor/track/comment FKs, unique event_key, no-self and kind/target constraints. Historical finite comment seconds are backfilled to ms without changing seconds/text/UUID. Existing relationships and activity remain. Actor/time/UUID and recipient/time/UUID indexes support feed and notifications. Actor/track row locks plus existing unique relationship keys make actions safe under concurrency. See SOCIAL_ARCHITECTURE.md.


## Milestone 7

Milestone 7 adds Case, CopyrightComplaint, ContentRestriction, AccountEnforcement, Appeal, Evidence and AuditEvent in the existing moderation app. Report gains nullable case/comment/repost relationships; all previous records and UUIDs survive. Explicit target CHECKs, claimant/key and case/kind uniqueness, PROTECT provenance and revision locks preserve integrity. PostgreSQL append-only triggers protect new and historical audits. See MODERATION_ARCHITECTURE.md and AUDIT_LOGGING.md.


## Final Milestone 8 integration

The final architecture, production/recovery/security status and external launch gates are
recorded in FINAL_MILESTONE_8_REPORT.md and PRODUCTION_RELEASE_CHECKLIST.md.
The generated FINAL_API_REFERENCE.md/openapi.json and REACT_INTEGRATION_GUIDE.md are the
current contract; earlier milestone reports remain historical evidence. M8 adds restricted
DB roles, encrypted recovery, offline MFA provisioning, private operations checks and
ordered moderation/audit indexes without replacing prior application functionality.
No React/frontend development is included.

## M47 — media relationship integrity

PostgreSQL enforces three composite foreign keys in addition to the model's
individual foreign keys:

| Constraint | Referencing columns | Referenced columns |
| --- | --- | --- |
| `upload_track_owner_fk` | `audio_uploadsession(track_id, user_id)` | `catalog_track(id, owner_id)` |
| `upload_version_track_fk` | `audio_uploadsession(version_id, track_id)` | `audio_mediaversion(id, track_id)` |
| `asset_active_version_track_fk` | `audio_audioasset(active_version_id, track_id)` | `audio_mediaversion(id, track_id)` |

The parent keys use composite unique indexes. All three foreign keys are
initially deferred, so PostgreSQL checks the whole transaction at commit.
Nullable version links still represent an upload that has yet to complete or
a version cleared by Django's deletion collector. Track deletion still
collects its own media and upload records. The composite constraints are
maintained by explicit migrations. The Django model retains its individual
foreign keys and deletion rules.

Explicit upload retry holds the owner and track locks, then locks the upload,
failed media version, and failed processing job. It queues all three in one
transaction and clears the old job lease. A missing or inconsistent version or
job leaves the existing state and quota intact. Status and list reads include
the processing job in the existing related-object query.

Identity lookups use PostgreSQL expression indexes on `UPPER(username)` and
`UPPER(email)`, matching Django's PostgreSQL `iexact` predicate. Existing
case-insensitive uniqueness constraints remain in place.
[Verification record](M47_DATABASE_COMPLETION.md)
