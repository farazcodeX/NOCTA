# M11 API mapping

The generated operation names below are prefixed with `staff_` in the
transport catalog. Every request uses the current ordinary bearer session.
Collections use trusted continuations on the same operation path.

| Operation                              | Input                                                                               | Authority and result                                                                    |
| -------------------------------------- | ----------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------- |
| `mfa_create`                           | Password, provisioned device identifier and TOTP                                    | Existing device verification. Returns configured lifetime and server capabilities.      |
| `cases_list`, `cases_retrieve`         | Page and page size or case UUID                                                     | Case summary and safe reports; detail includes recorded enforcement actions.            |
| `cases_history_list`                   | Case UUID, page and page size, optional date ordering                               | Case-specific immutable events. Normal intake actors are omitted from the case UI.      |
| `cases_transition_create`              | Case UUID, revision, optional state, assignee, note and HTTP(S) evidence references | Lifecycle, eligible-assignee validation, closure and reopening rules.                   |
| `cases_link_report_create`             | Case UUID, revision, report UUID and reason                                         | Same target and category validated transactionally.                                     |
| `cases_enforce_create`                 | Case UUID, revision, scope, kind, reason, optional expiry and true confirmation     | Action ID. Copyright acceptance and content enforcement are separate operations.        |
| `cases_restore_create`                 | Case UUID, revision, scope, exact action UUID, reason and true confirmation         | Selected action ID. Other actions and past session revocations remain effective.        |
| `copyright_list`, `copyright_retrieve` | Page and page size or complaint UUID                                                | Restricted complaint DTO with case revision, track, statements and evidence references. |
| `copyright_decide_create`              | Complaint UUID, current case revision, next state and note                          | Server-confirmed complaint transition.                                                  |
| `appeals_list`, `appeals_retrieve`     | Page and page size or appeal UUID                                                   | Staff detail adds current case and action context and submitted reason.                 |
| `appeals_decide_create`                | Appeal UUID, current case revision, outcome, note and expiry for modification       | Independent reviewer decision. The referenced enforcement remains server-authoritative. |
| `audit_list`, `audit_retrieve`         | Page and page size or event UUID                                                    | Read-only events, separately gated by the audit capability.                             |

Date order is available on audit, case history, copyright and appeals. See
[M11 capability audit](M11_CAPABILITY_AUDIT.md) for filtering and lookup limits.
