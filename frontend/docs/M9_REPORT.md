# M9 Creator Studio implementation report

## Delivered behavior

Account now links to protected Creator Studio: overview, owned-track collection,
new private draft, and an owner track workspace. Existing global navigation,
appearance, persistent player, profiles, library and notifications are retained.
There is no new analytics feed, sidebar, global capsule destination or audio owner.

Creators can edit title/description/genre/tags, search real credited artists,
choose visibility independently of publication, and validate/preview/save artwork.
Metadata and artwork are separate existing API writes. A partial artwork failure
retains the created draft ID and offers Save draft changes; an ambiguous create
failure requires checking My Tracks before another create. Buttons and in-memory
locks prevent duplicate submissions. Private artwork is fetched with the existing
authenticated client and displayed through revoked object URLs.

Uploads use the explicit existing initiate → multipart PUT → complete lifecycle.
The browser displays actual byte progress or an indeterminate native progress bar,
then queued/processing status. Completion never implies readiness. The configured
file/duration/artwork bounds and account quota come from actual server responses.
The decoder validates contents, duration, checksums and resource bounds. No browser
metadata, estimated progress, extension check or completion response activates audio.

Upload history is owner-fixed, paginated and recoverable after signing in again.
Files, upload IDs, bearer credentials and playback tickets are not persisted by
Studio. Reload intentionally signs out under existing M2 behavior. An incomplete
whole-file transfer must be cancelled and restarted with a reselected file. A
transferred session can be completed explicitly after an interrupted completion.
Transient failures expose server-authorized bounded retries; rejected media needs
a new file. Cancel waits for server confirmation. Status reads back off and stop
when terminal or hidden/offline; 429 gates status/actions using Retry-After.

Replacement is a candidate, not an optimistic source switch. The existing worker
atomically activates a successful version; old ready audio remains active on
failure/rejection. Studio previews and queue controls use M5's single audio element.
Publication/unpublish/delete have existing modal confirmation and real server
writes. Visibility remains separate from status; private published audio stays
private. Existing publication producers supply M8 follower notifications once.
Delete removes that ID through M5's existing remove control only after confirmed
soft deletion; server retention/evidence and playlist compaction remain authoritative.

## Permission and cache boundaries

Studio checks all restriction pages, verification and ownership before offering
creator operations. Catalog creation/edit/publication follows interaction policy;
audio upload uses its separate upload capability. Publish additionally needs
verification and ready audio. Credited artists cannot manage another owner's
track. Quarantined/hidden/taken-down/foreign/deleted resources remain governed by
existing querysets and services; races return safe 400/403/404/409 feedback.
Internal moderation reasons are never needed or displayed.

Queries are session-scoped. Mutations invalidate the owned collection/editor,
related track/library/account data and, when publicly relevant, discovery/social/
notification queries. Artwork is invalidated only when changed. Studio never
clears the whole query cache or reinitializes the player on navigation/metadata save.

## Additive backend work

The pre-implementation capability audit found no owner session collection or
creator limits DTO. Added authenticated `me/uploads/` and `me/upload-settings/`,
safe retry/cancel hints, and a typed active audio-state filter. Shared retry,
reservation and artwork constants retain existing values. Contract/reference
artifacts were regenerated strictly, yielding 129 operations. There are no model
changes or migrations. Decoder, worker, job leasing, quota ledger, storage,
publication producers and moderation/retention rules are unchanged.

## Secured integration runtime

The native runtime still fails the historical Bubblewrap UID-map preflight. The
supported Docker CI image passes the unchanged decoder runtime verification and
all 461 backend tests. Creator integration starts an actual API and process_audio
worker in that image with its own PostgreSQL container and private media volume.
It keeps nonroot UID1000, read-only root, all capabilities dropped,
no-new-privileges, the existing seccomp policy, decoder Bubblewrap/prlimit controls,
and 512 MiB/one-CPU worker bounds. Local runs do not claim named AppArmor enforcement;
hosted CI loads/verifies and supplies the existing `nocta-media-ci` profile.

A real storage fault in a disposable upload's private volume exercises transient
failure/retry; invalid actual bytes exercise decoder rejection. Worker STOP/CONT
signals capture genuine queued/processing states without relying on this host's
unavailable cgroup freezer. Request gating/aborts exercise actual transport timing
and failure; no integration API response bodies are mocked. The runner cleans up
only its own containers, volumes and temporary art fixtures. Decoder time/resource
limits and fencing are also covered by the full secured backend suite.

## Deployment and limits

Deploy the additive API with the frontend; existing installations need no new
migration. Retain the existing private media mount shared by API/worker, upload
body/time limits, decoder confinement and scheduled cleanup. A running secured
worker is required to move queued audio to ready. There are no new dependencies,
environment secrets or background services in the application.

Whole-file resumability, browser audio editing, extracted artwork, invented
analytics and speculative upload URLs are outside this milestone. Quota includes
reservations/retained versions, so the displayed difference is not a promise that
any particular replacement will fit. Server validation remains final.

Exact final commands, counts, visual evidence and hosted PR/CI availability are
recorded in [M9_RELEASE_AUDIT.md](M9_RELEASE_AUDIT.md). Visual choices and baseline
comparison are recorded in [M9_DESIGN_AUDIT.md](M9_DESIGN_AUDIT.md).
