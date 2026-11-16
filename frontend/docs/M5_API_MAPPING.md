# M5 playback API audit

Source: committed OpenAPI operations, AUDIO_STREAMING.md and catalog serializers.

| Operation                     | Request                                    | Authorization / result                                                                                   |
| ----------------------------- | ------------------------------------------ | -------------------------------------------------------------------------------------------------------- |
| tracks_retrieve               | GET tracks/{id}/                           | Policy-filtered metadata; public anonymously, private only authorized viewer.                            |
| tracks_playback_ticket_create | POST tracks/{id}/playback-ticket/, no body | Active JWT session; url and expires_in (default 60 seconds).                                             |
| tracks_stream_retrieve        | GET tracks/{id}/stream/                    | Anonymous public stream or session-bound ticket. Browser audio issues Range; 200/206, 416 invalid range. |
| tracks_waveform_retrieve      | GET tracks/{id}/waveform/                  | Same catalog policy; bearer auth via client; duration seconds and peaks.                                 |

All paths are under /api/v1/. 401 triggers the existing serialized refresh; 403/404 are indistinguishable unavailable states, 429 requires waiting, 503/network failures permit explicit retry. Ticket issuance is limited to 30/hour. Do not retry writes automatically. No playback-count writes are introduced: qualified session accounting is outside this player implementation.

The brief's prohibition on ticket URLs conflicts with the backend media contract. Tickets are used only in the audio element's src, never browser navigation, persistence, rendered text, application logs or errors. Anonymous playback uses the public stream directly. Queue persistence contains UUIDs only, and is cleared on session-boundary changes. No backend or schema changes.
