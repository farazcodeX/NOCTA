# Search API — Milestone 5

All paths are under `/api/v1/`. Read endpoints allow anonymous clients, apply public
policy even for owners, and use `NOCTA_RATE_DISCOVERY` (default120/minute). Responses
are private,no-store; no shared result cache is implemented. Existing JWT validation
still applies if a bearer header is sent. Errors use the existing error envelope;
invalid input400, invalid bearer401, hidden seed404, bad page404, throttle429.

| Method | Path | Parameters/body | Response |
|---|---|---|---|
| GET | search/ | q,type,ordering, filters below | Page<SearchResult> |
| GET | discovery/tracks/ | mode recent/oldest/popular/trending/related; track UUID for related; filters | Page<Track> |
| GET | discovery/ | retained alias of discovery/tracks/ | Page<Track> |
| GET | discovery/artists/ | bounded search | Page<Profile> |
| GET | discovery/playlists/ | bounded search, creator UUID, genre, ordering recent/oldest/title | Page<Playlist> |
| GET | discovery/taxonomy/ | kind genre/tag, q, exact name, page,page_size | Page<{name,tracks}> |
| POST | tracks/{id}/playback-sessions/ | authenticated JWT; empty body | 201 session |
| POST | playback-sessions/{id}/complete/ | authenticated same JWT session; {seconds:30} | 200 {credited:true/false} |

Search type is all (default: track/profile/playlist), track, artist, profile or
playlist. Artists are existing public profiles with eligible owned/credited tracks;
all does not duplicate an artist as both artist and profile. Filters: genre,tag,
artist UUID,published_after/before ISO timestamps,duration_min/max seconds,title;
these apply to track results. creator UUID applies to playlists. ordering is
relevance(default); recent/oldest/popular/trending require type=track. All orderings
have deterministic UUID tie-breakers. Search q empty returns an empty page; nonempty
queries need2–200characters, <=12words, no control characters. Query normalization
is NFKC/lowercase/whitespace folding. Simple PostgreSQL FTS, heading substrings and
trigram typo matches support multilingual input. No accent-insensitive stemming or
phonetic/transliteration feature is claimed. q may be used for autocomplete with
page_size=5; there is no separate suggestion endpoint.

Pagination retains `{count,next,previous,results}`, default20,max100. Taxonomy
rejects an overlarge page_size; the other list paginators cap it. Changing catalog
or ranking data can shift page-number boundaries. Filters never grant private
library access. Use the existing `/me/tracks/` library API for owner content.

Example `GET search/?q=moonlight&type=track&genre=ambient&page_size=20`:
```json
{"count":1,"next":null,"previous":null,"results":[{"entity_id":"e6b33db4-86a7-4424-a860-6690b0a3838b","label":"Moonlight Piano","summary":"gentle nocturnal music","kind":"track","sort_date":"2026-11-10T08:00:00Z","rank":50.27}]}
```
The example rank is illustrative; returned scores are calculated SQL expressions.
Genre/tag lookup: `GET discovery/taxonomy/?kind=tag&name=night`:
```json
{"count":1,"next":null,"previous":null,"results":[{"name":"night","tracks":1}]}
```
To browse those tracks use `GET discovery/tracks/?tag=night`. Taxonomy names derive
from eligible catalog metadata, not a second editorial taxonomy table. Counts are
public track counts, not plays. Empty/private-only labels disappear immediately.

Playback example:
```json
{"id":"fdb4f49d-ecc2-4538-a579-3553587eb5ae","track":"e6b33db4-86a7-4424-a860-6690b0a3838b","expires_at":"2026-11-10T10:00:00Z","completed":false}
```
Use the ID as `playback_session` on the authorized stream URL, optionally alongside
a same-session playback ticket. Wait for real playback progress; submit seconds to
the complete endpoint. See [playback policy](PLAYBACK_EVENTS.md). No new credential
is returned by playback-session creation. Full legacy Track/Profile/Playlist DTOs
and new schemas are available via `/api/v1/schema/`.
