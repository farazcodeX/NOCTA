# Following

Artists are real accounts/credits, not a separate followable identity. Public active
profiles may be followed immediately. Private/inactive/missing targets return404;
private profiles remain hidden under M2 policy. There is no followers-only grant,
follow-request state or approval/rejection API. Following never grants private-track
or playlist access. Self-follow400; anonymous/revoked JWT401; inactive actors denied.

PUT/DELETE `/api/v1/users/{username}/follow/` return204, derive the follower from
JWT and ignore supplied identity/count fields. Existing unique pair and non-self
constraints remain. Sorted user row locks prevent opposing follow deadlocks and
serialize duplicate writes. DELETE is safe even if target privacy changed/missing.
GET `users/{username}/followers/` and `following/` return paginated public active
profiles only. The profile DTO's `social` contains followers_count,following_count,
following. Counts exclude private/inactive counterpart profiles; following is true/
false for an authenticated requester and null for anonymous clients. The same nested
summary appears on `/me/`; no private relationship list is made public.

A new active relationship notifies its target unless self (self is forbidden).
Notification suppression is per actor/recipient/type/target/UTCday. Unfollow hides
that notification via live source checks; refollowing the same day reuses its read/
dismiss state. No public follow activity is generated, to avoid broadcasting graph
changes. Shared approximate throttle: NOCTA_RATE_SOCIAL_FOLLOW(default60/hour).
Advanced coordinated spam prevention remains future work.
