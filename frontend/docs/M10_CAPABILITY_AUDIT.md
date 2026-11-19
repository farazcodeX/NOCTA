# M10 capability audit

Baseline is main at `8d68c5a`, which merged PR #25. The user confirmed the 20
passing hosted checks on that merge event. The worktree was clean. The M9
replacement journey also passed locally against the secured worker.

Verified routes against OpenAPI, the frontend operation catalog, serializers and
services. Existing Studio reads restriction lists, but no frontend report,
appeal or restricted review workflow exists.

| Method and path under /api/v1 | Operation                    | Input and result                                                                                                                                                       |
| ----------------------------- | ---------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| POST reports/                 | reports_create               | One of track, playlist, account, comment, repost UUID plus reason and details. Copyright additionally requires contact_email and rights_statement. Returns report DTO. |
| GET reports/                  | reports_list                 | page/page_size, paginated owner report DTOs                                                                                                                            |
| GET reports/{id}/             | reports_retrieve             | Owned report DTO or 404                                                                                                                                                |
| POST reports/{id}/withdraw/   | reports_withdraw_create      | No body, returns confirmed report DTO                                                                                                                                  |
| GET me/restrictions/          | me_restrictions_list         | Paginated owned account actions, id/kind/created_at/expires_at/ended_at                                                                                                |
| GET me/content-restrictions/  | me_content_restrictions_list | Same dates and kind, with nullable track/playlist/comment/repost IDs for owned content                                                                                 |
| POST appeals/                 | appeals_create               | Exactly one account_action or content_action UUID and reason, returns safe appeal DTO with state                                                                       |
| GET appeals/                  | appeals_list                 | Paginated own appeals                                                                                                                                                  |
| GET appeals/{id}/             | appeals_retrieve             | Owned appeal DTO or 404                                                                                                                                                |
| POST review-access/           | review_access_create         | Username/password, returns access token alone                                                                                                                          |

Report detail includes the user's submitted details and optional copyright fields.
There is no case status or withdrawal eligibility flag. An open report can be
offered a withdrawal attempt, with final eligibility checked inside the server
transaction. Reports use ordinary JWT and creation requires interaction capability.
Server visibility checks apply to all targets. Matching duplicates return the
existing report, changed duplicates return 409. Withdrawn reports can be submitted
again. Withdraw requires both report and case to be open.

Appeals are available through ordinary or restricted authentication, as are both
restriction lists. An appeal is owned through the action's case subject.
The server enforces the configurable window and single-appeal policy. An
ineligible submission returns 400, and a duplicate returns 409. Safe appeal
responses provide identifiers, state and creation time. No decision text or
submitted reason is returned. Restriction DTOs omit internal rationale and staff.

User moderation views share the configurable moderation scope (default 30/hour).
Review access uses staff_mfa scope (default 5/minute, by client address for
anonymous callers). Honor 429 Retry-After. Other relevant errors are 400
validation/ineligibility, 401 expired or invalid credentials, 403 insufficient
permission and 404 unavailable details. Review credentials are accepted only
for active accounts using the existing backend rule, including suspended active
accounts. The endpoint returns one moderation-only access token with the
ordinary access lifetime and no usable refresh token.

The public Activity DTO provides an activity ID and track ID for reposts. Neither
identifies the repost row. M10 exposes no report action there until a genuine
repost identifier is available. The shared form accepts a real repost UUID where
a supported context supplies it. The ordinary copyright category uses its
existing fields and remains separate from formal legal intake. No staff routes
or backend changes are required.

Successful list, detail, withdrawal and review credential requests return 200.
Report creation returns 201 for a new report and for an identical duplicate
handled by the create mixin. Appeal creation returns 201. All report, appeal and
restriction reads require authentication. Invalid credentials at review entry
return 403. The request has no existing session requirement. Report list and
detail include only the signed-in reporter's records, even for a staff account
using those user-facing operations. User DTOs are served with private, no-store
cache headers.
