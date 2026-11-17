# M7 API mapping

Canonical sources: docs/openapi.json, generated frontend operations.json,
apps/accounts/{models,serializers,views,urls}.py,
apps/catalog/{serializers,views,filters,policy}.py and
apps/social/{models,services,summary,policy,views,pagination,urls}.py.
All requests use the existing authClient and generated operation names under
/api/v1/. No second transport, router, auth system or player.

| Feature / frontend location                  | Operation and request                                                                                     | Response / permissions                                                                                                                                                                    |
| -------------------------------------------- | --------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Profile / social/data.js, Profile.jsx        | users_retrieve GET users/{username}/                                                                      | Profile: id,username,first_name,last_name,biography,private,profile_url,avatar_url,social. Public active nonprivate unrestricted accounts; private/inactive/restricted/missing return 404 |
| Own-profile context / useAccount             | me_retrieve GET me/                                                                                       | Existing authenticated Me. Only id used for self-control detection; email/verified/quota never rendered on public profile                                                                 |
| Artist discovery / discovery/Collection.jsx  | discovery_artists_list GET discovery/artists/                                                             | Existing eligible public User profiles; profile links use returned username. No independent Artist entity or artist badge                                                                 |
| Search profile/artist links / Collection.jsx | Existing search_list via M3 Search                                                                        | Profile/artist results' label is canonical username (discovery.queries.unified assigns username); entity_id remains UUID. Not a human display-name guess                                  |
| Uploads / ProfileSection                     | users_tracks_list GET users/{username}/tracks/?status=published&visibility=public                         | Page<Track> owned by profile. Filtered before pagination; no private drafts rendered even to owner in public-profile collection                                                           |
| Credits / ProfileSection                     | tracks_list GET tracks/?artists={profile.id}&status=published&visibility=public                           | Page<Track> via actual artists M2M, not ownership. No merged/fabricated total                                                                                                             |
| Follow / FollowControl.jsx                   | users_follow_update PUT users/{username}/follow/, no body                                                 | Authenticated; 204. Self-follow 400, unavailable target 404, policy denial 403; duplicate follow idempotent via unique relation                                                           |
| Unfollow / FollowControl.jsx                 | users_follow_destroy DELETE same, no body                                                                 | Authenticated; 204. Removes existing relation even if target becomes unavailable; no optimistic state                                                                                     |
| Followers / ProfileSection                   | users_followers_list GET users/{username}/followers/                                                      | Page<Profile>, public active nonprivate unrestricted identities, ordered username                                                                                                         |
| Following / ProfileSection                   | users_following_list GET users/{username}/following/                                                      | Same envelope/filtering; different relation direction                                                                                                                                     |
| Public activity / ActivityList               | users_activity_list GET users/{username}/activity/                                                        | Page<Activity>, current public track-target events for visible actor; excludes playlist events. Optional kind filter not requested                                                        |
| Following feed / Feed.jsx                    | feed_list GET feed/                                                                                       | Authenticated Page<Activity> from followed actors plus self. Backend filters actors, targets and moderation; no follow events fabricated                                                  |
| Avatar / shared Cover                        | Returned avatar_url, same-origin raster image URL                                                         | Existing public avatar visibility policy, optional null. Person fallback on missing/failed profile image                                                                                  |
| Music interaction / LibraryTrack             | Existing tracks_retrieve, likes PUT/DELETE, playlists listing/detail/items and playback-ticket operations | Reuse M5/M6 contracts unchanged. See M5_API_MAPPING.md and M6_API_MAPPING.md                                                                                                              |

Social summary: followers_count and following_count are server-filtered counts;
following is boolean for authenticated viewers, null anonymously. No is_following,
public verified/artist state, hardcoded statistics or assumed track total.

Activity fields: id,actor,actor_name,kind,track,track_title,track_owner,playlist,
playlist_title,created_at. Exactly one target exists. Render known verbs for
like/repost/comment/publish_track/publish_playlist, link actual author username
and target UUID, and format the provided timestamp in the browser locale.
No activity is inferred from a Follow relation or a collection's last-updated time.

## Identity addition

ArtistIdentitySerializer now includes read-only username sourced from the same
visible User relation as id/name/avatar_url. This is the only backend application
change; it closes the UUID-versus-username routing gap documented in the capability
audit. No write behavior, permission, model, migration or new endpoint. OpenAPI and
operations fingerprint regenerated; existing identity/visibility test now asserts
the additional field. Real track/profile navigation verifies it without avatar-URL
parsing or matching nonunique display names.

## Queries, pagination and authentication

Profile key: ['social',scope,'profile',username]. Collection key:
['social',scope,operation,parameters,query]. Scope changes on login/logout/account
boundaries, not token refresh. Queries consume AbortSignals, use staleTime 0 and
keep no previous-account placeholders. Shared Environment cancels/clears cache at
session boundaries; Profile/Feed roots are keyed by scope.

Numbered pagination: page=1 initially, page_size=12; response
{count,next,previous,results}. Feed's optional signed-cursor mode is not requested.
The existing nextPage validator enforces trusted API origin, exact operation path
and forward page number; uniqueResults removes duplicate IDs across pages. Load
more is explicit, with pending/error/retry feedback. Profile sections are
shareable query-string destinations; private/unavailable parent profiles do not
start child queries.

Follow waits for the write then reads authoritative profile data before success.
That verified server response updates its scoped cache; related social/discovery/
account queries are invalidated. No automatic mutation retry or optimistic count
change. If confirmation fails, show failure rather than fabricated success.
Session-scope guards before/after requests prevent late cache updates across
accounts. Pending writes/refetches disable the control. 429 uses the returned
Retry-After deadline; 401 uses the existing refresh/session-forget flow; 403 and
404 have explicit messages; network/5xx failures remain unconfirmed.

M6 refreshLibrary and track comment/repost refresh now invalidate current social
queries, keeping activity/profile music consistent after music mutations. LikeTrack
uses the full authoritative track already provided by its parent instead of a
redundant tracks_retrieve per row; invalidation refreshes all relevant parents.
The sole M5 PlayerProvider and queue remain unchanged, including existing queue
size, ticket and renewal limitations. Browser reload still signs out by design.
