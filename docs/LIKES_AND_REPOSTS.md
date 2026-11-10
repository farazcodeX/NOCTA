# Likes and reposts

Existing Like/Repost rows and UUIDs are retained. Unique(user,track) constraints and
actor/track locks prevent concurrent duplicates. PUT `tracks/{id}/like/` or
`repost/` creates the authenticated actor's association and returns204; repeated PUT
is harmless. DELETE returns204 even after access changes, removes the actor's source
activity and never deletes the track. Other actors' identities/counts cannot be set
through request bodies. New actions require public published ready media, an active
public creator, and no deletion/takedown. Hidden/ineligible targets404, invalid JWT401.

GET `me/likes/` and `me/reposts/` retain owner-authorized track-library filtering and
Page<Track>. A formerly public track can remain visible to its own authorized owner
here, but never becomes public through a repost. Public reposter identity/original
track owner are returned by `users/{username}/activity/?kind=repost`. Existing user
activity is track-only; playlist publications are supported in personalized feed.

Track DTO adds read-only `social`:
```json
{"likes_count":2,"reposts_count":1,"comments_count":3,"liked":true,"reposted":false}
```
Counts reflect active public actors; anonymous personalized flags are null. Own
private-profile interaction flags may be true while public counts exclude that
profile. No denormalized counters exist. All three counts and requester flags are
batched into one union aggregate query for an entire page, preserving the original
four-query track/artist-library bound. Removing an action updates counts at read time.

Successful new actions add one compatible like/repost activity and notify the owner,
with per-day source-key suppression and no self-notifications. Undo hides the related
notification; redoing on the same day does not reset read/dismiss state. Rate:
NOCTA_RATE_SOCIAL_INTERACTION(default120/hour). Actions commit atomically with their
effects. Likes/reposts never create PlayCredit or alter popular/trending formulas.
