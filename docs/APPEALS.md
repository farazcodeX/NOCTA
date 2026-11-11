# Internal appeals

POST /api/v1/appeals/ accepts exactly one owned account_action or content_action
UUID and reason (1–10,000 characters). Eligibility lasts NOCTA_APPEAL_DAYS (default
30) after issuance. One appeal per action, enforced by database uniqueness and
actor/action locks. Pending appeals do not change enforcement. Third-party
identifiers cannot grant ownership. Own list/detail expose limited state only.
Suspended active users use review-access/; see ACCOUNT_ENFORCEMENT.md.

A different verified staff actor with review_appeals plus the applicable enforcement
permission can uphold, reverse, refer, or modify. Copyright cases also require
review_copyright. Original actor and appellant cannot decide their own appeal.
Reversal ends that action only. Modification requires a shorter future expiry.
Referred appeals remain reviewable; final outcomes cannot be overwritten. A case
revision and note are required. The original decision/history is preserved.
This is internal review, not a jurisdiction-specific counter-notice mechanism.
