# M10 API mapping

The implementation uses the generated operation catalog and existing API
transport. [Capability audit](M10_CAPABILITY_AUDIT.md)

| Surface                    | Operation sequence                                                                                           | Cache behavior                                                                                             |
| -------------------------- | ------------------------------------------------------------------------------------------------------------ | ---------------------------------------------------------------------------------------------------------- |
| Contextual report          | `reports_create` with the selected target key, reason and details. Copyright adds contact and rights fields. | Invalidate the corresponding session's report collection after confirmation.                               |
| My reports and detail      | `reports_list`, `reports_retrieve`                                                                           | Pages of 12 and detail keyed by UUID and session.                                                          |
| Withdraw                   | `reports_withdraw_create`                                                                                    | Replace detail with the returned DTO and invalidate the report collection.                                 |
| Restrictions               | `me_restrictions_list`, `me_content_restrictions_list`                                                       | Independent pages and retry controls for each list.                                                        |
| Appeal                     | `appeals_create` with one owned action and reason                                                            | Invalidate the corresponding appeal collection. Restriction state continues to come from its own endpoint. |
| Appeals history and detail | `appeals_list`, `appeals_retrieve`                                                                           | Pages of 12 and UUID-keyed details.                                                                        |
| Restricted access          | `review_access_create` followed by the two restriction reads and three appeal operations                     | Isolated cache and credential tied to the review route.                                                    |

The common continuation validator accepts only links to the expected operation on
the configured API origin. The standard client handles normal JWT rotation.
The review route supplies an access token to the same transport through a five
operation allowlist and has no refresh path. Queries and pending writes receive
abort signals. Mutations guard against duplicate clicks and honor Retry-After.
Collection errors use the shared retry controls. No report, credential or appeal
form is persisted in browser storage.

Reports use `open`, `investigating`, `resolved`, `dismissed`, and `withdrawn`.
Appeals use `pending`, `referred`, `upheld`, `reversed`, and `modified`.
The service handles appeal deadlines and whether an existing report can still be
withdrawn. The UI shows feedback from the confirmed operation and offers no
claim of automatic restoration.
