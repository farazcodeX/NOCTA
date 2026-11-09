# Assumptions and open questions

Status: Milestone 0 review register, 2026-11-09. Decisions can be revised before implementation. No answer is fabricated and an unanswered provider/legal question does not prevent a local architecture blueprint. The full master development brief was not supplied; this document identifies where that limits certainty.

## Working assumptions

| ID | Assumption | Consequence if incorrect |
|---|---|---|
| A01 | Preserve the already implemented backend at baseline `afbb253`; M0 is docs only | Reimplementation would need separate authorization and migration/compatibility plan |
| A02 | Single-host private/library usage is the first deployment; public community follows | Multi-host availability needs object storage/shared delivery and earlier operational investment |
| A03 | Confirmed stack stays Python/Django/DRF/PostgreSQL; React is entirely outside current backend phase | Revisit API consumption requirements later, without adding frontend now |
| A04 | Initial track access is owner-only private or public published; no unlisted/password/follower-only tier | Additional grants require explicit schema, policy and cache/revocation design |
| A05 | Playlist collaborators gain item-editing permission, not private-track permission | Shared private tracks need a separate grant model, not an implicit playlist leak |
| A06 | Track owner controls administration; multiple artists are attribution rather than joint ownership | Joint ownership needs claim/approval/transfer policy and audit trail |
| A07 | Defaults 100 MiB, one hour, 1 GiB reserved quota are acceptable starting limits | Adjust staging, reservation, worker limits and pricing after workload decisions |
| A08 | MP3 128 kbit/s stereo44.1k suffices for first playback; originals retained privately | Lossless/multiple-rendition delivery affects quota, processing and bandwidth costs |
| A09 | Console mail suffices for local testing; production needs a reliable email provider | Generic account flows need outbox/retry and configured sender/delivery evidence |
| A10 | No public anonymous uploads, payments, live broadcasts, DRM or royalty accounting | Major scope change requires new threat and data model review |
| A11 | Existing 60-second playback ticket TTL is retained; next-request application auth is initial revocation boundary | CDN/object grants require an explicit acceptable exposure period and edge checks |
| A12 | Staff moderation is required before any public release; early private deployment can use minimal restricted operator workflow | Public launch cannot rely on an unattended report table |

## Decisions requiring review

| Question | Recommended default / decision owner | Gate |
|---|---|---|
| Is there a separate master brief or exact first-release feature set? | Product: review this staged scope; keep social/notifications outside personal-library minimum | Before M1 scope commitment |
| Expected users, simultaneous listeners, uploads/day, typical duration and music-library size? | Product/operations: supply a workload envelope; performance numbers in requirements are hypotheses | Before M4 sizing/M8 load test |
| Hosting country/region and provider availability/compliance? | Owner/legal/operations: verify actual legal eligibility, residency and service access. Client timezone does not establish residency or legal location | Before selecting managed storage/email/production host |
| Is AWS S3 available and affordable for delivery traffic; should R2 be preferred? | Operations: S3 target default, compare measured storage/request/egress budgets and R2 custom-domain restrictions before provisioning | Before object-storage implementation |
| Must public audio remain instantly revocable across a CDN? | Product/security: next-request denial for Nginx; future signed grants <=60 s with documented in-flight limitation, no absolute revocation promise | Before CDN design |
| Are private tracks shareable with named people or only owned library? | Product: owner-only initially; no unlisted links as permission grants | Before changing policy |
| Can credited artists refuse/approve attribution or own external profiles? | Product: keep existing linked attribution initially; TrackCredit+claim/acceptance flow later | Before public multi-creator expansion |
| Should public publication require ready audio and verified email? | Recommend yes; current backend allows metadata-only publication, so this is a planned behavior change | M3/M4 acceptance |
| Does quota mean original bytes, reserved capacity or actual originals+derivatives? | Product/operations: reserve both plus headroom, report used_bytes as reservations; reconcile actual output | Before billing/limits promise |
| Do deleted originals require retention and is source download ever offered? | Product/legal: no original-download endpoint initially; retention/deletion proposal needs approval | Before M4 cleanup policy |
| What copyright jurisdiction, takedown evidence, appeals, reinstatement and repeat-infringer policy apply? | Legal/product: design foundational records now, approve workflow with qualified guidance before public launch | M7 public-launch blocker |
| What personal data erasure, analytics consent and retention rules apply? | Privacy/product: analytics deferred; proposals are 30-day logs/raw events and 90-day notifications, legal hold separate | Before production retention or analytics ingestion |
| Which notification channels and opt-ins are required? | Product: recipient-scoped in-app first; email only with explicit preference/transactional purpose | Before notification implementation |
| Is staff MFA and a restricted admin network available? | Security/operations: require before public operation; do not assume default Django admin includes MFA | M7 |
| What availability, RPO/RTO and operating budget can be supported? | Operations: evaluate proposed 15-min RPO/4-hour RTO through WAL/media backup and restore drill; no commitment without evidence | M8 |
| Is exact SoundCloud feature parity required? | Product: no; current product patterns derive from supplied brief. Direct help access was blocked | Before parity claims or scope growth |

## Known baseline gaps and validation limits

No source changes are made to close these in M0: ready-audio publication gate, asynchronous isolated probing, staging reservation/expiry, actual derivative byte reconciliation, worker backoff/retry tooling, production delivery integration, scheduled reconciliation, private object adapter, notification/outbox and analytics. Existing read policies distinguish owner metadata access from moderated playback; keep that distinction explicit in tests.

Source research successfully used official repository documentation for Django5.2, DRF, PostgreSQL17, FFmpeg, Boto3, Cloudflare R2 and SimpleJWT. Direct official documentation-site and SoundCloud-help requests were denied by network policy; speculative source paths returned unavailable. These limitations are disclosed in [technical decisions](TECHNICAL_DECISIONS.md). Live provider pricing, production performance, CDN behavior and legal policy were not verified.

Architecture review is not a security audit or production deployment test. Current regression results belong in the final change report; proposed load, restore, provider and isolation tests in the roadmap are not described as passed. Backend source, migrations, dependency manifests and lockfiles remain unchanged by the milestone.

## Review and stop condition

All nine required documents are present in `docs/`; [product requirements](PRODUCT_REQUIREMENTS.md) links them. Review scope and assumptions, resolve release-blocking policy/provider questions when their gates arrive, then explicitly authorize the next implementation milestone. **Stop after Milestone 0. Do not begin Milestone 1 automatically.**
