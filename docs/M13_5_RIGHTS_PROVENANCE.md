# M13.5 Phase 2 — Rights provenance

## What the service records

`apps.rights` stores three append-only records. `TrackRightsRecord` is an
ordered, immutable snapshot for a track, with an explicit predecessor and
exact active media UUID where one exists. The highest unique version number
is current. Track-row locks serialize updates, a unique successor prevents
branching, and PostgreSQL rejects cross-track predecessors and update/delete
operations. `UploadRightsDeclaration` snapshots the uploader, upload, policy
version, exact displayed text, answers, acknowledgements and acceptance time.
`RightsDecision` records the staff actor, case reference, decision, reason,
time and reviewed version. Runtime role provisioning denies destructive access
to all three history tables.

Composition, master and artwork bases are distinct. The accepted answers also
carry performer, producer and third-party-material acknowledgements. Optional
details include attribution, the exact licence name and version, licence and
source URLs, rights holder, expiry date and an opaque evidence reference.
Creative Commons requires a licence name, version and URL. URLs are stored as
text and are never fetched. The optional evidence reference is write-only
through the API and is never resolved to files by this feature.

A declaration records what the uploader stated. A review records a staff
decision. Publication remains the product state. Copyright complaints and
moderation restrictions retain their existing independent workflows.

## Upload and publication

Creator Studio reads the server's current declaration and terms from
`GET /api/v1/me/upload-settings/`. It submits the policy version, acceptance and
answers alongside the normal upload initiation. Policy wording and the version
must be changed together. The server snapshots its own text and timestamp.

The declaration is optional on initiation so compatible clients can still
transfer and process drafts. Publishing a newly activated rendition requires
an accepted current declaration for its exact active media. The legacy
`POST /api/v1/tracks/{id}/audio/` accepts the same structured declaration as
a JSON multipart field called `rights_declaration` and uses the same services.
Both publication routes and Track PUT/PATCH use the same check.

An undeclared draft candidate can finish processing and be previewed under
ordinary owner policy. The owner can attest the ready recording using the
rights API before publishing. The worker rejects an undeclared candidate if
the track is published when it would otherwise activate, including a publish
race. The previous active version remains in place. Failed, cancelled and
expired transfers keep any accepted snapshot. Replaying the original
initiation returns the same session if the original declaration and existing
upload identity fields match. Later re-attestation does not change that replay.

The worker appends the new current rights version in the active rendition
transaction. Owner re-attestation appends a current snapshot for the ready
rendition and a new immutable declaration version if the rendition has an
associated upload. Legacy sources without an upload session get an owner
statement in the new track record. Superseding declarations does not erase
staff decisions. The latest staff block or explicit resolution applies across
record versions. Review alone never removes a block. Effective expiry is
checked from the start of the declared expiry date in UTC.

## APIs and permissions

| Route under `/api/v1/` | Access and output |
| --- | --- |
| `GET tracks/{id}/rights/` | Owner only. Current declaration record and effective status. |
| `POST tracks/{id}/rights/` | Verified owner with existing upload and interaction capability. Send the declaration and the current `expected_record` ID. Stale writes return 409. |
| `GET staff/tracks/{id}/rights/` | Ordinary live JWT, session-bound staff MFA and `review_copyright`. Paginated historical records with predecessor, media and declaration IDs and a latest-decision revision reference. |
| `POST staff/tracks/{id}/rights/` | Same staff boundary. Send the current `record`, its `previous_decision` or null, `kind`, `reason`, and optional same-track copyright `case`. The response returns a safe event receipt. |
| `GET staff/tracks/{id}/upload-declarations/` | Same staff boundary. Paginated accepted snapshots, including those on failed or cancelled candidates. |

Rights routes are private and no-store. The public track schema has no rights
fields. Owners get their own statement and safe status. The staff endpoints
omit reviewer identity, internal decision reasons, evidence references and
storage keys. Existing protected audits record that a rights decision occurred.
The normal playback-ticket, stream GET/HEAD/Range and waveform routes check
disputed, revoked and expired status before media delivery. Existing ready,
published legacy audio retains its normal playback behavior. This phase
does not deliver a demo catalog, public provenance DTO or evidence viewer.

## Migration and deployment

`rights.0001_initial` creates the tables. `rights.0002_seed_and_protect`
walks tracks in primary-key batches and appends a single `legacy_unverified`
record where missing. It captures the existing active media UUID when present
and changes no track, owner, artwork, media or moderation record. It invents
no uploader, declaration or review. Run existing migrations and runtime-role
provisioning before starting new web and worker versions. Avoid old writers
during cutover. Migration rollback is supported only before non-seed
provenance exists. Once rights activity exists, retain the history and
roll back application code or deploy a forward fix. Historical foreign keys
protect references against hard deletion. Current product track deletion
remains soft and normal retirement of media does not delete history.

The five M13.5 demo, external catalog, label, royalty and commercial flags
default to false and reject true or malformed settings. Demo access and its
trusted grant source, evidence access and retention policy, legally approved
production wording, and public rights disclosure remain separate decisions.
The current factual attestation text requires policy-owner review before any
production rollout that collects real declarations.

[Architecture mapping](M13_5_API_MAPPING.md) · [API reference](FINAL_API_REFERENCE.md)
