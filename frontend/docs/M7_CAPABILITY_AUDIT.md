# M7 capability audit (before implementation)

Starting main: f62e1f1fd6b4274072c8ca2fe9a8ef6bf0cce296; clean checkout;
M6 merge #21 and three M6 implementation commits verified in Git. The separate
M6 release audit was read on its original branch; it is not part of main and is
not copied into M7. No existing M7 branch was returned by remote ref inspection.

Evidence: accounts models/serializers/URLs/views; catalog models, filters,
ProfileTracks, TrackSerializer/ArtistIdentitySerializer; social models/services/
policy/summary/views/pagination; discovery queries; canonical docs/openapi.json.

| Capability           | Backend support                                          | Actual API operation                                         | Frontend action                                                          |
| -------------------- | -------------------------------------------------------- | ------------------------------------------------------------ | ------------------------------------------------------------------------ |
| Public user profile  | Verified                                                 | users_retrieve (username); users_list                        | Implement shareable /profiles/:username                                  |
| Artist profile       | User-backed only; no Artist model or artist-status field | discovery_artists_list returns eligible public User profiles | Reuse public profile; never label every User an artist or invent a badge |
| Follow user          | Verified, authenticated PUT, no body, 204                | users_follow_update                                          | Follow other public active users                                         |
| Unfollow user        | Verified, authenticated DELETE, no body, 204             | users_follow_destroy                                         | Unfollow with authoritative refresh                                      |
| Followers list       | Verified, public filtered Page<Profile>                  | users_followers_list                                         | Paginated profile links                                                  |
| Following list       | Verified, public filtered Page<Profile>                  | users_following_list                                         | Paginated profile links                                                  |
| Artist's tracks      | Ownership and credit are distinct                        | users_tracks_list (owner); tracks_list with artists UUID     | Separate public Uploads and Credits; reuse M5/M6 controls                |
| Social activity feed | Verified, authenticated followed actors plus self        | feed_list                                                    | Protected /feed; real events only                                        |
| Public user activity | Verified, track-target events only                       | users_activity_list                                          | Profile activity section                                                 |
| Profile statistics   | Followers/following counts plus nullable following       | Profile.social from ProfileSummary                           | Display returned counts; no fabricated track total or verified status    |

Public profiles omit email, verification, quota and private-account information;
private/inactive/restricted profiles return unavailable. Avatar is optional.
Follow state is social.following (null anonymously), not is_following. Unique
follower/followee constraint makes follow idempotent; self-follow is rejected.
Unfollow can remove a relation without requiring the target to remain visible.
Relationship lists and statistics filter private/inactive/restricted identities.

Tracks: a User owns tracks and may be credited via Track.artists M2M. Artist
search eligibility is owning OR being credited on public playable content; it is
not a permanent account type. Public profile does not expose artist/verified
flags. users_tracks_list is ownership, never described as all artist credits.

Feed returns actual Activity fields: actor UUID, actor_name username, kind,
track/track_title/track_owner, playlist/playlist_title, created_at and id. It is
not a follow-event stream: model requires exactly one track OR playlist target.
Public activity excludes playlist events. Policy hides private/restricted actors,
inaccessible/deleted/moderated targets and moderated interactions. No invented
uploads, follows or notification events. Page envelope is count,next,previous,
results; cursor mode is optional and will not be requested. Numbered pagination
uses the existing trusted-origin/path validation.

## Narrow integration gap

Track.artist_details currently returns only id/name/avatar_url, while the public
profile detail route is keyed by username. Display names are not unique and UUIDs
are not accepted by users_retrieve. Inferring usernames from image URLs fails
for absent avatars. Add only read-only username to ArtistIdentitySerializer,
backed by the existing User relation and existing visibility filtering. This
additive identity field allows reliable credit links without speculative lookups.
Regenerate schema/operation fingerprint and verify with real API integration.
No new entity, endpoint, write policy, database migration or dependency is needed.
