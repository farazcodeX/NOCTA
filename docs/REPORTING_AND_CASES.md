# Reports and cases

POST /api/v1/reports/ accepts exactly one track, playlist, account, comment or
repost UUID, a controlled reason and nonempty details (maximum 10,000 characters).
The authenticated user is always the reporter. Targets must be currently visible;
private third-party content cannot be probed through reporting. Categories are
abuse, copyright, other, harassment, hate, spam, fraud, impersonation, unsafe and
inappropriate. Choices live centrally on Report; changes require reviewed code.
Legacy copyright reports require contact_email and rights_statement; formal
copyright intake is a separate resource and is preferred for new integrations.

Same reporter/target/category and matching description returns the original report;
a changed description conflicts (409). Withdrawal is idempotent and allowed only
while both report and case are open. GET list/detail returns only the requester's
records, including for staff. It contains no internal case notes or reporter IDs.
No count of reports automatically restricts anything. Intake uses a shared scoped
30/hour per-user budget in addition to transaction/uniqueness controls.

Cases: open → investigating or dismissed; investigating → escalated, resolved or
dismissed; escalated → investigating, resolved or dismissed. Closed cases can
reopen to investigating with a reason. Closure requires a resolution. All writes
require revision, otherwise 409; missing/invalid transitions return 400. Assignment
requires an active staff member with review_cases. Notes/evidence-reference URLs
are append-only audit entries, never fetched server-side. No arbitrary URL fetch
or public evidence proxy exists. The case API is the mutation workflow; Admin
provides read-only inspection. Link-report is explicit and auditable.

The retained reports/{id}/resolve/ route now requires permissions and MFA. It
records both legacy history and new enforcement records. Its suspend operation
retains historical account-deactivation semantics (is_active=False); restoration
of that legacy deactivation also requires an administrator to reactivate the
account. New clients must use capability-based case enforcement instead.
