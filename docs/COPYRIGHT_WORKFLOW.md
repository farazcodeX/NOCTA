# Copyright workflow

Authenticated claimants POST /api/v1/copyright-complaints/ with track, key,
contact_email, claimant_name, rights_holder, work, description, signature,
declarations and optional evidence_references (at most ten HTTP(S) URLs).
NOCTA_COPYRIGHT_DECLARATIONS configures required acknowledgement names; defaults
are authority and good_faith. Every configured declaration must be true, with no
unknown declarations. The identity/work/contact fields are the baseline intake
schema, not a jurisdiction-specific legal form. Policy owners must review their
necessity, wording, privacy and retention before deployment. No claim of legal
compliance, verified ownership, statutory takedown deadlines or counter-notice is made.

The claimant sees only their ID, state and submission timestamp. Contacts,
signature and evidence references are visible only to OTP-verified copyright
reviewers in the staff API. Intake key retries return the same complaint; changed
payloads conflict. A complaint gets a dedicated case, not an ordinary abuse report.

Transitions: submitted → review/rejected; review → information/accepted/rejected;
information → review/rejected; accepted/restricted → resolved; rejected/resolved →
review (reason required). Case revisions protect all decisions. Reviewers record
a note. Acceptance alone does not restrict content. A separate, confirmed content
action requires both review_copyright and enforce_content, and a complaint in
accepted/restricted state. Quarantine sets complaint state restricted, preserves
files and applies live access policy. Restoration is separately authorized.

Information requests are internal workflow states: staff must obtain supplemental
material through the platform's adopted secure operations process; no email or
public claimant-upload transport is fabricated. Owner content notices expose the
action ID for an internal appeal without revealing the claimant or internal notes.
Appeals are not statutory legal counter-notices. No automatic permanent deletion.

`NOCTA_COPYRIGHT_REQUIRED_FIELDS` configures which baseline identity/contact/work/
description/signature fields must be supplied. Unknown field names fail startup.
All supplied values remain type/length validated; track, intake key and declaration
object are always required. Complaint rows snapshot the required-field and
acknowledgement policy used at submission. Changing environment policy is an
operator-controlled deployment operation; no unaudited public policy editor exists.

## Uploader provenance

M13.5 tracks uploader declarations and staff rights decisions separately
from complaint and enforcement state. An authorized staff decision can
reference a same-track copyright case. A complaint transition, appeal outcome
or new declaration does not edit the provenance history or clear an
independent block. See [rights provenance](M13_5_RIGHTS_PROVENANCE.md).
