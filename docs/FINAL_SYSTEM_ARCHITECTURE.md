# Final system architecture

NOCTA is one Django5.2/DRF modular monolith, PostgreSQL17, and private local media.
Accounts own credentials/profile/quota/session state; catalog owns tracks/playlists;
audio owns uploads/versions/processing/delivery; discovery owns indexed search and
qualified playback credits; social owns relationships/comments/feed/notifications;
moderation owns reports/cases/copyright/enforcement/appeals/evidence/audit.
`nocta.operations` is control-plane tooling, not a new public service.

Production: TLS Nginx → Gunicorn → PostgreSQL; a separate non-root Python worker
claims PostgreSQL jobs and runs FFmpeg/FFprobe only through Bubblewrap. Nginx reads
private media solely after Django emits an internal redirect. There is no public
media directory, Redis, broker, object-storage adapter, CDN, microservice or frontend.
The web process and Nginx share an edge network; DB/worker use an internal network.
Only Nginx8443 is published through the configured host HTTPS port. SMTP egress is
from web, not the decoder. Roles and schema release are separate from web startup.

Invariants: actor→target row locks protect quotas/catalog/social state; case revisions
protect moderation decisions. Current policy is queried before public results and
media handoff, including old tickets. Filesystem writes are not DB transactions:
immutable attempt keys, leases/fencing, retained ready versions and garbage tracking
preserve playable audio on failed replacement. DB constraints enforce identity,
ordering/idempotency and explicit moderation targets. Evidence holds protect original
versions through cleanup; no release/purge policy is invented.

This is a single-host media architecture. Capacity is the durable filesystem's
capacity, not unlimited cloud storage. One worker consumes one job at a time;
multiple consumers use SKIP LOCKED but must share the same media volume. Adding hosts
requires a designed storage/delivery adapter and privacy/consistency verification.
See INTEGRATION_AUDIT.md, PRODUCTION_DEPLOYMENT.md and the release checklist.

M13.5 adds immutable track provenance, upload declarations and staff rights
decisions. Audio activation switches the active rendition and appends its
provenance in one transaction. Playback and publication consult the rights
policy alongside their existing checks. See [rights provenance](M13_5_RIGHTS_PROVENANCE.md).
