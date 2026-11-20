# M13.5 Phase 1 — Rights Provenance and Demo Catalog

## Audit scope and revision

This audit describes `origin/main` at `393ffa223d593c905a05ff781ab9cb563ef09f80`,
the merge of M11 PR #27. The checkout was clean before creating
`feat/m13-5-rights-provenance` from that revision. The GitHub Actions API
returned `Forbidden` for the merge SHA. Earlier PR screenshots and local
results are evidence for their own revisions only.

No `AGENTS.md` is present in the checkout or workspace root. The requested
design guide is [docs/APPLE_DESIGN_LANGUAGE.md](APPLE_DESIGN_LANGUAGE.md) in
this revision. The audit also used the [README](../README.md), [development
runbook](DEVELOPMENT.md), [backend architecture](FINAL_SYSTEM_ARCHITECTURE.md),
[frontend architecture](../frontend/docs/ARCHITECTURE.md), [OpenAPI](openapi.json),
[API reference](FINAL_API_REFERENCE.md), and [moderation API](MODERATION_API.md).
Code and routing take precedence over historical milestone descriptions. Phase
1 ends at this document. All proposed interfaces below require approval before
implementation. The design freeze applies to all existing screens.

## A. Existing architecture

### Track and audio lifecycle verified in code

| Stage | Implementation and authorization |
| --- | --- |
| Create track | [TrackViewSet](../apps/catalog/views.py) calls [catalog.services.create_track](../apps/catalog/services.py). A live authenticated, active, verified creator with upload and interaction capability creates a `Track`, normally private and draft. The existing track UUID precedes its upload. Credits do not confer ownership. |
| Initiate upload | [Initiate.post](../apps/audio/upload_views.py) calls [uploads.initiate](../apps/audio/uploads.py). It locks the actor and track, checks ownership, moderation and quota, reserves bytes and creates an `UploadSession`. Existing uniqueness covers the uploader's idempotency key and a single pending upload per track. `replace=true` is required when an asset already exists. |
| Receive and complete | [uploads.receive and complete](../apps/audio/uploads.py) validate bounded multipart bytes, signature and checksum using the private store. Completion promotes staging to the original key, creates the candidate `MediaVersion`, creates the first `AudioAsset` if needed, creates a `ProcessingJob`, and attaches the candidate to the upload session. A replacement leaves the current asset active while processing. Completion is replay-safe after the candidate is attached. |
| Process and activate | [process_audio](../apps/audio/management/commands/process_audio.py) runs [claim_job, reserve_work, process_one and activate](../apps/audio/services.py). PostgreSQL leases fence stale attempts. [decoder.py](../apps/audio/decoder.py) runs bounded FFmpeg/FFprobe in the Bubblewrap jail. Successful activation updates the ready asset and its active-version pointer inside a transaction. Failure, rejection or cancellation does not swap in the candidate. [Cleanup](../apps/audio/cleanup.py) retires eligible unheld versions and retries file deletion. |
| Compatibility upload | `POST tracks/{id}/audio/` calls [AudioView.post](../apps/audio/views.py) and [audio.services.upload](../apps/audio/services.py), which invokes the same initiate, receive and complete services. Its GET returns owner-only asset metadata. The route is a write entry point for declaration enforcement and does not serve original bytes. |
| Publish or unpublish | `POST tracks/{id}/publication/` and ordinary Track PUT/PATCH converge at [catalog.services.update_track and check_publication](../apps/catalog/services.py). Publication requires a verified owner with publish capability and a ready asset. Status, visibility, soft deletion and moderation are separate. Publication may emit a follower activity and notification via [social.services.publication](../apps/social/services.py). |
| Play | [audio.views.playable](../apps/audio/views.py) checks catalog visibility, active owner, takedown and readiness. `Stream.get/head`, `Waveform.get` and `PlaybackTicket.post` share it. The asset supplies the current rendition; streaming supports older ready assets with no active-version FK. [PlaybackTicketAuthentication](../apps/audio/authentication.py) validates the track-bound signed URL and its live JWT session. |
| Measure and discover | [discovery.queries.public_tracks](../apps/discovery/queries.py) has its own public queryset used for search, rankings, taxonomy and related content. [discovery.events.start, delivered and complete](../apps/discovery/events.py) use real stream handoff, session identity, timing and version linkage to award bounded play credits. The current public-only measurement path will need a demo-specific policy decision. |

In execution order, the verified path is **Track → UploadSession → staged bytes
→ MediaVersion and ProcessingJob → activation into AudioAsset → authorized
playback**. [Audio models](../apps/audio/models.py) keep one asset per track,
multiple media versions per track and an optional upload-to-version link.

### Adjacent boundaries verified in code

- [catalog.policy.tracks_for](../apps/catalog/policy.py) combines published,
  public, ready tracks with the signed-in owner's eligible tracks.
  [moderation.policy.visible](../apps/moderation/policy.py) excludes live
  hide/quarantine and suspended owners. Discovery adds a public-profile
  condition. Preserve these differing baseline predicates. Playlist item
  visibility, share metadata, likes, comments, feed, notifications, and
  profile tracks have independent call sites and serializers.
- This revision has no invitation model, grant issuer, redemption API or demo
  flag in the application, route table, OpenAPI or deployment settings.
  Normal JWTs are bound to live revocable `AuthSession` rows.
  [Restricted review access](../apps/moderation/api.py) mints a
  moderation-only credential for a suspended active account. Ordinary JWT and
  playback-ticket authorization reject it. Profile privacy, playlist
  collaborators, credits and Django staff roles do not confer demo access.
- [Moderation services](../apps/moderation/services.py) create a dedicated
  `Case` for each formal copyright complaint, preserve applicable media with
  `Evidence`, and use case revisions for decisions. Complaint acceptance and
  enforcement are separate. Appeals refer to a specific account or content
  action. The existing appeal may end that action and does not alter other
  restrictions or holds. `StaffPermission` requires a live ordinary session,
  applicable Django permission and session-bound MFA. Case and global audit
  access are distinct. [The append-only database
  trigger](../apps/moderation/migrations/0003_audit_integrity.py) and [database
  role provisioning](../nocta/operations/database.py) protect current audit
  rows. The rights design must bring its own tables into those protections.
- Listener notifications use [social.policy](../apps/social/policy.py) and
  [notification views](../apps/social/notification_views.py) for recipient,
  preference and current target visibility checks. [Operations
  status](../apps/audio/management/commands/operations_status.py) and
  [metrics](../nocta/operations/metrics.py) emit private alerts and exit status.
  There is no configured rights alert delivery or live operator notification
  integration in the repo. Keep rights changes out of follower/public feeds.
- React remains JavaScript, JSX, Vite, React Router and TanStack Query.
  [Creator Studio](../frontend/src/features/studio/Editor.jsx) uses
  [MetadataForm](../frontend/src/features/studio/MetadataForm.jsx),
  [UploadPanel](../frontend/src/features/studio/UploadPanel.jsx) and
  [studio data hooks](../frontend/src/features/studio/data.js) for draft creation,
  upload validation, multipart progress, polling, retry and publication.
  [TrackDetail](../frontend/src/features/track/TrackDetail.jsx) relies on
  server permissions for owner and contextual actions. The shared
  [PlayerProvider](../frontend/src/features/playback/Player.jsx) uses bearer
  requests for signed-in metadata and waveform, a signed URL for audio, and a
  bare stream URL for anonymous listeners. Private artwork uses
  bearer-fetched blobs in existing views. The [staff
  workspace](../frontend/src/features/staff/routes.jsx) has a separate,
  memory-only MFA grant and cache. Reuse the [generated API
  transport](../frontend/src/services/api.js), [session
  client](../frontend/src/authentication/client.js), existing field and dialog
  components, semantic [theme tokens](../frontend/src/design-system/theme.css),
  and shared accessibility patterns. Use feature-scoped additions only.
- Production Compose/Nginx delivers the API and Admin with internal media
  handoff. The checked-in Nginx configuration returns 404 for the SPA root.
  The React application and Vite development proxy exist separately. Audit the
  actual SPA deployment, trusted origins and authenticated-media behavior before
  rollout. Test through real PostgreSQL and Chromium using
  `uv run python scripts/check_backend.py`, `npm run check --prefix frontend`,
  the [browser CI jobs](../.github/workflows/frontend-javascript.yml), and
  [verify_media_http.py](../scripts/verify_media_http.py) for the real Nginx
  handoff. Update OpenAPI and the generated operation catalog in Phase 2 with
  the existing export commands. No runtime change or runtime test is needed
  for this documentation-only phase.

## B. Proposed data model and write boundaries

| Record | Relationships and invariants |
| --- | --- |
| `TrackRightsRecord` | Immutable version of rights facts. FK to Track, monotonic version number unique per track, captured author and timestamp, source type, optional declaration and an explicit association with the covered media. Store terms, scope and form/policy version as approved by legal. Owner amendments append a new row. A backfill row has no uploader, declaration, legal assurance or inferred approval. |
| Current version | One explicit pointer per track on a rights aggregate, with a same-track database constraint or equivalent enforced invariant. Use the existing track row lock for allocation and pointer changes. Reads select the pointer and fold the ordered events, never infer current from timestamps. If a projection is needed for query performance, update it in the same transaction and keep it rebuildable from history. |
| `UploadRightsDeclaration` | One immutable snapshot per upload session, written with ordinary verified owner rights and the existing upload-initiation transaction. Relate uploader, track and session using server-derived identity. Bind it to the completed candidate's immutable version identity. Reuse the declaration on identical idempotency replay and on retry of the same candidate. Reject a changed declaration on the same key. An amendment is a new track rights version, never an edit to this snapshot. |
| Rights-status history | Append events for review, dispute, expiry, revocation and authorized resolution. Include ordered version/track scope, reviewed rights and media references, decision type, actor or system provenance, timestamp and applicable expiry, plus an optional link to an existing Case. Transactional expected-current revision and locking prevent stale or concurrent approval. Reuse moderation audit for references and operational correlation, with separate access for confidential notes. Protect rights versions and events against row updates and deletion, including bulk SQL and runtime-role reprovisioning. |
| Demo catalog approval | Separate version-scoped approval and withdrawal events with reviewer identity, validity window, current rights version and exact media identity. Compute the live catalog from eligible published versions and these events. Neither publication nor a rights declaration adds a track by itself. A rights amendment or media replacement invalidates approval for the prior scope. A reviewer must approve the new scope explicitly. |
| Existing copyright case | Optional references from rights events to the existing Case and its protected evidence or complaint. Use the current complaint and appeal workflows. A complaint or its acceptance alone does not mark rights disputed. A staff action under the approved policy records that outcome. Reversing a content action does not clear an independent rights block. |

Proposed initial implementation uses a narrow rights service and the existing
actor-then-track serialization rules. Only authorized owners may submit
declarations or append owner amendments. Only staff with the approved
least-privilege Django permission and existing MFA may make review decisions.
Assigning that permission and deciding whether it is a new codename or a
narrow existing copyright capability are approval items. Approvers cannot edit
claimant or uploader statements. Prevent one person's review conflicts if policy
requires separation of duties.

An upload declaration describes the candidate. An existing active rendition
keeps its rights record while the candidate is queued, failed, rejected or
cancelled. The successful fenced activation transaction advances the effective
rights pointer with the asset swap. A metadata-only amendment applies to the
current covered media under a fresh version and requires fresh demo review.
On asset removal the history remains. Preserve hard track-wide rights blocks
across amendments, activation and replacement until an authorized event ends
them. Superseding a declaration is never itself an override. Model case, upload
and media references so existing retirement and account/track retention policy
are preserved. Keep stable identifiers for retired media without imposing a new
permanent hold by default. Where actual bytes must be retained, use the existing
evidence workflow and legal policy. Define explicit behavior for deleting an
account with rights records before choosing FK deletion semantics.

## C. API mapping

Paths below are relative to `/api/v1/`. Existing method and path names come from
[OpenAPI](openapi.json), with one runtime exception. `Stream.head` handles
HEAD on the stream route, although the checked-in schema lists only GET.
Declare that existing behavior when updating the contract. New routes are
candidates for Phase 2.

| Existing API / endpoint | Proposed change | Authentication | Authorization | Response visibility | Tests |
| --- | --- | --- | --- | --- | --- |
| `POST tracks/`, `GET/PUT/PATCH tracks/{id}/`, `POST tracks/{id}/publication/` | Preserve product state and owner controls. Use central audience filtering on reads and shared publication service for any approved rights validation. Rights facts cannot be mass-assigned through Track metadata. | Existing optional read JWT and authenticated write | Existing owner and scope checks, plus demo read policy when enabled | Public eligible metadata only; any new owner status is a minimal safe summary | Variant reads, PUT/PATCH/action parity, owner fields absent from other viewers, non-demo regression |
| `POST tracks/{id}/uploads/` and `POST tracks/{id}/audio/` | Add bounded declaration to initiation. The legacy multipart write must receive equivalent validated declaration or be explicitly retired through a compatibility plan. Both share the same enforcement in the service. | Ordinary JWT | Existing verified owner, quota, upload and moderation policy | Declaration receipt/status only to owner; no storage key | Missing, false, malformed declarations, changed idempotency replay, legacy write parity, unchanged quota on rejection |
| `PUT uploads/{id}/content/`, `POST uploads/{id}/complete/`, `POST uploads/{id}/retry/`, `GET/DELETE uploads/{id}/`, `GET me/uploads/` | Reuse current transfer, polling, cancellation and retry. Bind declaration to candidate at completion and promote at activation. Avoid sending declaration or evidence on every poll. | Ordinary JWT | Existing uploader checks plus declared candidate binding | Existing owner-only metadata and safe declaration status | Concurrent activation/amendment, failed replacement, expiration, replay, terminal responses and cleanup |
| `GET/POST tracks/{id}/rights/` (new) | Owner reads a bounded provenance history and appends an amendment to the active scope. Revision/idempotency protects concurrent writes. | Ordinary JWT | Track owner only | Own declaration facts and safe decision status, with no staff notes or claimant identities | Cross-owner denial, stale writes, immutable history, track-wide deny preserved |
| `GET/POST staff/tracks/{id}/rights/` (new) | Staff reads authorized history and records reviewed status and demo approval decisions. Separate append-only event types under one resource, optional case reference. | Ordinary live JWT and MFA | Narrow rights permission, plus existing copyright/evidence permission for linked sensitive resources | Staff only; least-privilege projection and `private, no-store` | Role isolation, MFA expiry, stale decisions, audit transactionality, wrong version and wrong case |
| `GET tracks/`, `me/tracks/`, profile track lists, discovery/search, playlist item lists, share, feed, notifications and related facets | Apply viewer-aware demo filtering before counts, paging, ranking and nested DTO assembly. Preserve a distinct owner management read so an ineligible draft can still be remediated. Reuse existing listing endpoints for the demo catalog. | Current JWT rules with a live approved demo grant where required | Server checks viewer grant and track eligibility on every relevant read | Eligible catalog metadata only, owner management data scoped to the owner | Mixed eligibility playlists, known UUIDs, facet and count leakage, share links, cached client state, notification suppression |
| `POST tracks/{id}/playback-ticket/`, `GET/HEAD tracks/{id}/stream/`, `GET tracks/{id}/waveform/`, `GET tracks/{id}/artwork/` | Gate all protected media reads before ticket issuance, file lookup, range parsing or proxy handoff. Recheck on each request including old tickets. Route authenticated demo artwork through existing bearer-blob components. | Existing JWT or stream ticket as appropriate; demo requires a live ordinary session and grant | Current rights + media + demo approval + access + existing visibility/moderation | Eligible media only, private no-store delivery | Anonymous/direct URL, wrong session, old ticket, grant revocation, full/HEAD/Range/If-Range, no media validators for denials |
| `POST tracks/{id}/playback-sessions/`, `POST playback-sessions/{id}/complete/` | Keep existing non-demo credit behavior and block demo playback credits by default. Reuse the shared gate before any allowed accounting. | Live ordinary JWT | Existing session/track/version match, plus approved demo measurement policy | Bounded status only | Old session after denial, no demo contribution to public stats, unchanged non-demo credit |
| `copyright-complaints/`, `staff/copyright/`, `staff/cases/`, `appeals/`, `staff/appeals/`, `staff/audit/` | Reuse these workflows. Reference case/action IDs from appropriate rights events. Keep complaint and appeal DTOs isolated from provenance and from general staff queues. No new claimant or evidence byte endpoint. | Existing ordinary, scoped restricted review or MFA as documented per route | Existing owner, reviewer, case and auditor checks | Separate claimant/owner and staff DTOs. Protected evidence and internal notes stay under their own authorization | Complaint acceptance separation, reversal and overlapping blocks, review-token denial at rights APIs, audit/claimant isolation |

Invitation issuance, redemption and authorization are unresolved because no
implementation is present at this revision. The phase proposes no endpoint
until the approved single grant source is identified. Keep demo mode disabled
until grant validation is available and passes end-to-end tests.

## D. Playback authorization matrix

Apply the following rules in order. On any denial, return the existing
unavailable or authentication error shape without exposing the reason to
unentitled viewers. Rights denial takes effect for new requests even if the
track stays published. An owner or staff management read does not imply
permission to consume media.

| Demo mode | Track and effective rights | Viewer, grant and demo approval | Expected playback |
| --- | --- | --- | --- |
| Either | `disputed`, `revoked`, or `expired`, including an applicable track-wide block or effective licence expiry | Any viewer or grant, even with prior approval or a valid ticket | Deny |
| Either | Deleted, taken down, owner suspended/inactive, active hide/quarantine, missing ready rendition or other existing playback exclusion | Any viewer | Deny under existing rules |
| Off | `legacy_unverified` | Anonymous or signed-in listener meets existing public published ready visibility | Allow existing product playback. No legal clearance and no demo eligibility. |
| Off | `legacy_unverified` or another non-denying status | Eligible owner and ready draft/private media | Allow existing owner preview. No staff or collaborator bypass. |
| Off | Other non-denying status, including submitted or awaiting review | Existing eligible viewer and published/public ready track | Preserve current non-demo behavior. A stricter publication gate needs separate approval. |
| Off | Any otherwise eligible rights status | Viewer fails current visibility, ownership or session checks | Deny |
| On | Draft, unknown or missing rights for the active rendition, `legacy_unverified`, pending/unreviewed, or any status outside the approved demo eligibility set | Any viewer, even if invited or an owner/staff member | Deny demo playback |
| On | Published and current rights eligible for demo | Missing, expired or revoked approval, or approval targets another rights/media version | Deny |
| On | Published and current rights eligible, with live matching approval | Anonymous, invalid session, moderation-only session, or authenticated viewer without an active authorized demo grant | Deny |
| On | Published, current rights eligible, live matching approval | Live ordinary session plus live approved grant, and otherwise eligible under existing policy | Allow. Private inclusion for non-owners requires the approved grant scope to explicitly cover this track. Until approved, retain the existing private/owner guard and deny. |

Proposed demo eligibility requires review specifically covering this use,
territory and time window when applicable, plus approval for the exact active
media. Define the final approved rights enum and legal eligibility before code.
The demo allowlist is independent of moderation `restricted` and cannot override
a moderation block. Prefer fail-closed handling of unknown rights data in demo.
During normal rollout use an explicit, bounded migration compatibility path
so existing tracks do not lose playback solely because backfill is incomplete.
Treat corruption or version mismatch after cutover as unavailable and observable.

## E. Media-delivery security

| Surface | Verified delivery and proposed controls |
| --- | --- |
| Original and staged audio | Originals and staging reside under private `LocalPrivateStorage`, consumed by worker and operational roles. `GET tracks/{id}/audio/`, upload status and Admin diagnostics are metadata, with no original-byte endpoint found. No raw keys, paths or object-store URLs should enter rights, demo or download DTOs. Keep staging, scratch and originals outside public mounts. |
| Active rendition | `Stream.get/head` authorizes before resolving the playback file. Local mode streams from private storage. Production authorizes in Django, then hands a key to Nginx via `X-Accel-Redirect` to internal `/_protected/` or `/_protected_head/`. The [production config](../deploy/nginx.production.conf) exposes only separate static files and no public media alias. Enforce every denial before redirect and leave denied responses without file metadata. |
| HEAD, Range and validators | A denied request must not obtain bytes, size, ETag, Last-Modified, Content-Range or redirect. Check normal GET, HEAD, closed/open/suffix Range, invalid/multi-range and If-Range before and after rights, grant, moderation and approval changes. Cover the Django and real Nginx branches, including direct requests to both internal locations and guessed file paths. Authorization precedes accounting and any conditional-response optimization. |
| Signed URL | Ticket issue and each stream request must check live demo grant, current rights and approval. Bind demo tickets to mode, active media and rights/policy revision where needed to prevent old URLs serving replacement content or surviving a demo-mode cutover. Preserve ordinary ticket semantics where possible. Existing signatures bind account/session/track and TTL, not a demo grant. Query strings must stay out of logs, referrers and persisted client state. A short ticket does not recall delivered bytes or end an already authorized HTTP response. |
| Artwork and waveform | Track artwork is a separate optional-auth route through `ImageView`, so it needs its own demo gate. Playlist artwork and avatar routes currently protect their own objects. Filter those projections where they reveal private demo membership or content. Waveforms are separately readable via the shared `playable` check. Reuse authenticated blobs for protected artwork, revoke blob URLs with viewer/route changes, and avoid falling back to a public image URL. |
| Evidence and internal data | Existing `moderation.Evidence` points to retained private media and metadata. Staff copyright DTOs have protected textual references, no byte-delivery API. Keep evidence separate from the stream, media ticket and public model serializers. Treat URLs as metadata only. Do not fetch remote evidence or introduce an evidence download route in this milestone. Audit and restrict shell, DB and backup access under the existing operating policy. |

Do not cache authenticated demo metadata or media in shared proxies, a CDN or
a service worker. Check private/no-store headers for success and denial.
Delivery tests must cover stale URLs after replacement, account/session or
grant revocation, and clip/Range requests that began before a policy change.
The repository config is evidence for the checked-in proxy, not confirmation
of production ingress, static mounts, or an external hosting provider.

## F. Migration plan

1. Add rights tables, immutable-write constraints and nullable current
   references. Leave ownership, catalog state, quota, source files, version
   pointers, artwork and moderation rows intact. New track creation should
   initialize the provenance aggregate transactionally once the new writer is
   deployed. Plan a writer/backfill order that excludes a mixed rollout creating
   tracks without rights state.
2. Backfill in bounded deterministic primary-key batches using historical
   models. Include all existing tracks, including unpublished, private, deleted
   and media-less records. Create a single initial `legacy_unverified` version
   and pointer for each still-unseeded track. Preserve exact active-media
   identity when present. A legacy asset with no `active_version_id` or a track
   with no audio remains explicitly unbound, with unknown declarations.
   Leave uploader, attestation, reviewer/clearance, dates of purported review and
   demo approval absent. Rerun safely without replacing a newly written record.
3. Reconcile row counts, orphan/mismatched pointers and missing links on a
   production-shaped copy. Verify snapshots of publication, active assets,
   quota, moderation and evidence before and after. Test existing read and
   authorized playback behavior in normal mode. Complete pointer validation
   before enabling demo. Use database privileges and trigger checks to prove
   immutability under the actual runtime role.
4. Reverse seed data only when demonstrably untouched and still migration-owned.
   Remove only that seed pointer/row using migration-role privileges with
   explicit trigger-safe ordering. If operator, uploader or case work now
   references seeded records, stop destructive schema reversal, export and
   retain provenance under the approved retention policy, and use feature
   disablement plus a forward fix or application rollback with tables intact.
   Never cascade backwards into tracks, media, copyright cases, notices or
   unrelated audit data. Add a reversible disposable-database migration test
   and an explicit refusal test for rollback after live rights activity.

## G. Feature-flag plan

Use [`nocta.config.env_bool`](../nocta/config.py) in Django settings. It trims and
normalizes the existing explicit boolean spellings and raises
`ImproperlyConfigured` on invalid or empty values. Document valid settings in
`.env.example`, the configuration inventory and release checklist only after
approval. No database flag, admin toggle, React-controlled security flag or
dynamic rollout framework.

| Setting | Proposed default and guard |
| --- | --- |
| `NOCTA_DEMO_MODE` | `false`. A `true` deployment must have migrated schema, verified private delivery and the single approved grant source. Missing or invalid authorization denies demo reads. Never fall back to public catalog visibility. |
| `NOCTA_EXTERNAL_CATALOG_ENABLED` | `false`. Reject `true` at startup. |
| `NOCTA_LABEL_CATALOG_ENABLED` | `false`. Reject `true` at startup. |
| `NOCTA_ROYALTY_REPORTING_ENABLED` | `false`. Reject `true` at startup. |
| `NOCTA_COMMERCIAL_LICENSING_ENABLED` | `false`. Reject `true` at startup. |

Test unset, explicit false and invalid values for all five settings and
reject external/commercial true values in every settings module. Apply the
same config across web and workers. Treat any SPA mode hint as presentation
only. No Jamendo/Audius clients, placeholders, stubs or external commercial
features are part of this design.

## H. Risks and decisions for approval

| Owner | Decision or risk |
| --- | --- |
| Product and operations | Identify the single trusted source for demo invitations/access and how it binds to an ordinary live session. No source exists in this checkout. Decide scope, expiry, explicit revocation, and whether approved private tracks may be shown to non-owners. Resolve this before enabling demo or designing invite endpoints. |
| Product | Choose exact pending/reviewed/effective state names, whether ordinary publication gets a separate gate and whether owners can preview otherwise ineligible tracks outside demo. Confirm that private demo playback stays outside public ranking, broadcasts and analytics. Define the old upload API compatibility schedule. |
| Legal | Approve declaration wording, what a declaration actually attests, permitted material, rights-holder authority, territorial and time limits, acceptable evidence, reviewer role separation, complaint-to-dispute rules, restoration criteria and what may be said publicly. Resolve retention, access, erasure, export and case-hold policy before collecting real information. |
| Backend and security | Review existing staff role provisioning, grant revocation, association invariants for rights/media/track, idempotent upload retries and lock order across rights updates, activation and moderation. A new declaration must never clear an active dispute or bypass a hold. Track publication, demo approval, moderation and rights each have independent state. |
| Media and operations | Verify no proxy/CDN or alternative app deployment exposes originals or caches private demo data. Multi-process config skew, legacy assets without a version pointer, already-buffered media, authenticated artwork and old playback tickets each need explicit tests. Runtime role privilege provisioning must never restore mutation privileges on append-only rights tables. |
| Release | Rehearse rollback and backfill under real PostgreSQL and representative catalog size. Verify no notification, nested playlist, share payload, search count or related item leaks a demo record. Restore host egress and observability only through the existing operating process. Confirm hosted CI through an authorized GitHub view. |

Phase 2 remains pending review of this mapping.

## Phase 2 implementation notes

The implementation preserves the Phase 1 audit above. The current rights
version is the highest unique per-track version in a database-validated chain.
This derives the current version without a second mutable pointer. Rights
decisions bind to that version and use a same-record decision revision on
write. The existing `review_copyright` permission and session-bound MFA guard
staff provenance. Staff history and candidate upload declarations are separate
paginated reads so accepted declarations remain inspectable after cancellation
or failure. Playback checks apply to audio and waveform delivery in normal
mode. Demo admission, private demo artwork/catalog filtering and grant
management are deferred. See the implemented contracts and cutover procedure
in [Phase 2 rights provenance](M13_5_RIGHTS_PROVENANCE.md).
