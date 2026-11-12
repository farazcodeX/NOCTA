# Discovery/search API mapping — M3.1

Sources: canonical generated `docs/openapi.json`, `apps/discovery/views.py`, queries,
catalog/account serializers and the existing protected image views. All reads below
are GET under `/api/v1/` and apply public visibility policy. Responses use
`{count,next,previous,results}`; default page size 20, maximum 100. Clients retain
original filters and only follow a validated next page number on the trusted origin
and expected endpoint.

| Feature         | Endpoint / operation                            | UI parameters                            | Results                                                                     |
| --------------- | ----------------------------------------------- | ---------------------------------------- | --------------------------------------------------------------------------- |
| Track discovery | discovery/tracks/ / discovery_tracks_retrieve   | mode,genre,tag,artist,page,page_size     | Track DTO with artwork_url, genre,tags,duration, artists and artist_details |
| Artists         | discovery/artists/ / discovery_artists_list     | page,page_size                           | Public Profile DTO with avatar_url                                          |
| Playlists       | discovery/playlists/ / discovery_playlists_list | page,page_size                           | Playlist DTO with artwork_url                                               |
| Taxonomy        | discovery/taxonomy/ / discovery_taxonomy_list   | kind,page,page_size                      | name,tracks (public track count, not plays)                                 |
| Search          | search/ / search_list                           | q,type,ordering,genre,tag,page,page_size | entity_id,label,summary,kind,sort_date,rank,image_url                       |

Browse's generated schema now describes `PaginatedTrackList`, integer page/page_size
with defaults/bounds, UUID artist/track, numeric durations, date filters and supported
mode values. Requests above the size cap are clamped; invalid/nonpositive sizes use
the paginator's default. Invalid pages return 404. Browse retains both established
operation IDs, including the `/discovery/` alias. The frontend pagination exception
was removed: all query keys are validated against the generated operation catalog.

`artists` remains the backward-compatible UUID array used for writes. Additive,
read-only `artist_details` contains `{id,name,avatar_url}` for the same visible active
credits. Name is the real first/last name when present, otherwise username; avatars
are null when absent. Both representations respect existing credit visibility and
prefetched relations. Empty credits are `[]`; there is no UUID/name guessing.

Search's additive `image_url` is nullable for every result kind: track/playlist
artwork or artist/profile avatar. It uses the same protected URL helpers as the full
DTOs, not raw storage paths. Missing fields return null; private/hidden entities
remain excluded, and every image fetch still passes the existing authorization
policy. No per-result media lookup query or fake URL is introduced.

Search supports all/track/artist/profile/playlist; non-relevance ordering requires
track type. Queries are 2–200 characters and at most 12 words. Track filters do not
apply to profile/playlist records. Public requests omit bearer credentials, so an
expired unrelated session does not block discovery. Query caches remain memory-only
and clear across account changes. There is no personalized recommendation API;
related music needs a seed and the social feed is a separate feature.
