# M11 capability audit

M10 PR #26 merged at `0a7513c`. The repository owner independently verified
all 11 hosted checks, including the Creator Studio integration. M11 is based
on the freshly fetched merge.

The canonical OpenAPI, final API reference, integration guide, reporting,
copyright, appeals, enforcement, staff security and onboarding documents
were checked against the moderation serializers, views, services, Django
permissions and global throttling configuration.

| Workflow    | Established server behavior                                                                                                                                                                   |
| ----------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Step-up     | Live ordinary JWT, existing device, password and TOTP. The server binds verification to the session and token version. It owns replay, lifetime and rate limits.                              |
| Cases       | `review_cases`. Paginated queue ordered by creation and ID, with no server filters. Detail and history have related reports and internal records. Transition and link use case revision.      |
| Enforcement | Case access plus applicable enforcement permission; copyright cases additionally check copyright permission where required. Confirmation, scope, target and expiry are validated server-side. |
| Copyright   | `review_copyright` protects claimant contact, identity, signature and declarations. Decisions require case revision. Acceptance is separate from enforcement.                                 |
| Appeals     | `review_appeals` for reads. Decisions also require independent actor, applicable enforcement permissions and copyright permission where needed. Decisions require case revision.              |
| Audit       | `read_audit` for the global immutable log. Case-specific history uses `review_cases`.                                                                                                         |

The original copyright response omitted required decision revision and the
related track. The original staff appeal read reused the public status DTO and
omitted the case, revision and appellant's submission. The step-up response
omitted its configured expiry and did not distinguish a session needing MFA
from a missing operation permission through a machine-readable code. Case detail
omitted authoritative timings for actions eligible for restoration. The
implementation fills these gaps through additive fields on existing staff
responses and a staff-only appeal serializer. It keeps the public appeal DTO,
database, endpoints, request fields and policy enforcement intact.

The case queue has only page and page size in the contract. The other queues
advertise ordering and search through DRF. Ordering uses serializer-backed
fields. No staff queue configures search fields, so search does not filter those
lists. The UI offers date ordering where operative and relies on server paging.
There is no eligible-assignee or unlinked-report lookup in the staff API. Staff
supply existing IDs, and Django validates association and eligibility.
