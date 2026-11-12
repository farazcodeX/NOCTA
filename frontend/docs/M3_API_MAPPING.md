# M3 API mapping — audited before UI implementation

Sources: docs/SEARCH_API.md, docs/DISCOVERY.md, canonical OpenAPI,
apps/discovery/views.py, queries.py, catalog/account serializers and routed views.
All endpoints below are GET under /api/v1/, permit anonymous public reads, and
return {count,next,previous,results}. Default page size 20; maximum 100.

| Feature                 | Endpoint / operation                            | Used query parameters                    | Results                                                                                                         |
| ----------------------- | ----------------------------------------------- | ---------------------------------------- | --------------------------------------------------------------------------------------------------------------- |
| Recent/trending/popular | discovery/tracks/ / discovery_tracks_retrieve   | mode,genre,tag,artist,page,page_size     | Track DTO: title, artwork_url, genre,tags,duration, artist UUIDs; no embedded artist names or popularity scores |
| Artists                 | discovery/artists/ / discovery_artists_list     | page,page_size                           | Public Profile DTO                                                                                              |
| Public playlists        | discovery/playlists/ / discovery_playlists_list | page,page_size                           | Playlist DTO                                                                                                    |
| Genre/tag taxonomy      | discovery/taxonomy/ / discovery_taxonomy_list   | kind,page,page_size                      | name,tracks (public catalog count, not plays)                                                                   |
| Unified search          | search/ / search_list                           | q,type,ordering,genre,tag,page,page_size | entity_id,label,summary,kind,sort_date,rank; no artwork                                                         |

Search supports all/track/artist/profile/playlist; non-relevance sorting requires
track type. Query is 2–200 characters, at most 12 words. Track filters do not apply
to profile/playlist results. The UI exposes track genre/tag and documented sort
orders; other supported filters need not be exposed as unused controls.

No personalized music recommendation endpoint exists. Related music needs a seed
track and is not personalization. The authenticated feed endpoint is followed/self
social activity, not a music recommendation feed; it is omitted from this scope.
Anonymous public requests intentionally omit bearer credentials. Expired credentials
do not block public discovery; M2's authenticated session behavior is unchanged.
Responses use private,no-store; query caching is only in memory, with the existing
20s stale/5min inactive policy and cancellation/cache clearing on account changes.
Discovery throttle defaults to 120/min; 400 invalid input, 401 invalid supplied
bearer, 404 bad page/hidden seed, 429 with Retry-After.

Contract discrepancy: Browse uses GenericAPIView pagination in implementation and
is documented as paginated, but its OpenAPI query list omits page/page_size and
incorrectly describes a single Track response. Add only those two known documented
query keys to the existing transport for discovery_tracks_retrieve; do not change
backend/schema/generated operation metadata. Search and other lists already expose
pagination keys. Next URLs are validated for trusted origin and expected path;
only the next page number is used, retaining the original filters and ordering.
