# Milestone 7 API contract

All paths below are under `/api/v1/`. Lists retain standard bounded pagination;
resource IDs are UUIDs. Authenticated requester always supplies identity implicitly.
All moderation responses are `private, no-store`. Errors retain
`{error:{code,message,details}}`: malformed/invalid state400, unauthenticated401,
permission/MFA403, unavailable/foreign ID404, stale revision or duplicate payload409,
rate429. No anonymous copyright or public evidence endpoint is created.

| Method/path | Permission | Request | Response/audit |
|---|---|---|---|
| POST reports/ | live account | exactly one target, reason, details; legacy contact fields for copyright | 201 Report; report.created |
| GET reports/, reports/{id}/ | reporter only | paging | Report page/detail, no notes or reporter identity |
| POST reports/{id}/withdraw/ | reporter, open report/case | empty | Report; report.withdrawn |
| POST reports/{id}/resolve/ | verified staff, review_cases and applicable copyright/content/account permissions | action=investigate/dismiss/resolve/takedown/suspend, note | status; legacy and new audit |
| POST copyright-complaints/ | live account | CopyrightInput (see COPYRIGHT_WORKFLOW) | 201 id/state/created_at; copyright.submitted |
| GET copyright-complaints/, copyright-complaints/{id}/ | claimant | paging | own limited status |
| GET staff/cases/, staff/cases/{id}/ | MFA + review_cases | paging | case targets/category/state/assignee/revision/resolution |
| POST staff/cases/{id}/transition/ | MFA + review_cases | revision, optional state/assignee/note/evidence_references | Case; case.changed |
| POST staff/cases/{id}/link-report/ | MFA + review_cases | revision, report, reason | Case; report.linked |
| POST staff/cases/{id}/enforce/ | MFA + review_cases + enforce_content/enforce_accounts; copyright also review_copyright | revision, scope=content/account, kind, reason, optional expires_at, confirm=true | 201 {id}; content.enforced/account.enforced |
| POST staff/cases/{id}/restore/ | MFA + review_cases + applicable enforcement permission | revision, scope, action, reason, confirm=true | {id}; action.restored |
| GET staff/copyright/, staff/copyright/{id}/ | MFA + review_copyright | paging | sensitive complaint details; never ordinary report DTO |
| POST staff/copyright/{id}/decide/ | MFA + review_copyright | revision, state, note | staff complaint; copyright.decision |
| POST appeals/ | owner (including restricted review session) | exactly one content_action/account_action, reason | 201 limited Appeal; appeal.submitted |
| GET appeals/, appeals/{id}/ | appellant | paging | limited Appeal, no internal decision notes |
| GET staff/appeals/, staff/appeals/{id}/ | MFA + review_appeals | paging | Appeal status/action references |
| POST staff/appeals/{id}/decide/ | independent MFA reviewer + review_appeals + enforcement (+copyright where needed) | revision, state, note, expires_at for modification | Appeal; appeal.reviewed |
| GET staff/audit/, staff/audit/{id}/ | MFA + read_audit | paging | immutable event DTO, including internal notes |
| POST staff/mfa/ | live staff JWT + password | password plus offline-provisioned device/token | verification detail, lifetime, and console capabilities; MFA audit |
| POST staff/roles/ | MFA superuser + manage_staff | staff account, roles, reason, confirm=true | detail; role audit and session revocation |
| POST review-access/ | existing active account credentials | username/password | restricted access token; review.access |
| GET me/restrictions/ | owner, normal/restricted session | paging | own account action IDs/kinds/timing |
| GET me/content-restrictions/ | owner, normal/restricted session | paging | own content action IDs/target UUIDs/timing |

Shared moderation budget:30/hour/user across intake, status and staff operations.
MFA/review credential endpoint:5/minute via scoped cache throttles. Existing account,
media and social limits stay in place. Throttles are approximate and complement,
not replace, authorization, row locks and uniqueness. Normal JWT sessions and OTP
proofs are required for staff; a restricted review token cannot verify staff MFA.

CaseChange notes/evidence URLs are bounded to10,000 characters/ten URLs. No URLs
are fetched. Expiry must be in the future, content/account kinds must match scope
and target. Report target visibility and category are validated before persistence.
Staff mutations audit transactionally. User reads never expose staff notes,
claimant contact, reporter identity, raw storage keys or OTP credentials. Error
responses may intentionally avoid distinguishing nonexistent/hidden resources.

Strict generated OpenAPI includes request/response serializers. Commands and
administrative permissions are documented in STAFF_SECURITY; case history and
evidence metadata are inspected through read-only Admin and the audit API.

`GET staff/cases/{id}/history/` provides a paginated case-specific audit history to
MFA-verified case reviewers; global audit access still requires read_audit.
Case responses include related report ID/reason/details/status/timestamps, without
claimant contact or reporter identity. Staff must use copyright-specific permission
for the sensitive complaint DTO. `NOCTA_RATE_MODERATION` and
`NOCTA_RATE_STAFF_MFA` configure the default budgets with validated rate syntax.

Staff reads with insufficient MFA proof respond with 403 and
`staff_mfa_required`. The step-up response provides `expires_in` seconds and
the current console capability snapshot. Every operation still verifies the
live session, MFA and applicable permissions. Case detail includes recorded
action IDs and timing. Staff copyright responses include the case revision
and track, and staff appeal detail includes the current case revision,
referenced action and submitted reason. The appellant's own DTO is unchanged.
