# M24 premium visual evolution

## Starting point and design audit

Work began on a clean `feat/frontend-m23-search-music-exploration` at `302eb99fed6ba32b020fcbea3b44659a571ab9b3`, on local branch `feat/frontend-m24-premium-visual-evolution`. No AGENTS.md was present in the workspace. The tracked design guide, frontend architecture and redesign notes, and M20–M23 audits informed the changes.

The horizontal capsule and wide top inset kept navigation consistent on small screens but left much of a desktop unused. Home led with generic copy above the catalog. Discovery put taxonomy and artists below its music even on wide monitors. The persistent player had playback controls and a queue, but compact mode lacked a larger listening view. M22 already provided public artist highlights and M23 already provided grouped keyboard-accessible search. Their existing contracts and interaction patterns carried forward.

## What changed

| Area | Decision and implementation |
|---|---|
| Shared shell | ShellFrame loads listening.css. FloatingNavigation keeps one landmark and one set of destinations. A sticky, labeled rail at 64rem and above anchors the account and appearance controls. Its popover opens toward the workspace. Below 64rem the capsule stays at the top. The desktop dock aligns to the main column. |
| Home | Welcome uses the same recent-release query as its New releases list. A spotlight pairs real artwork and artist identity with Play, Queue and a Track Detail link. It favors a recent track with working artwork and advances when a cover fails. A catalog without usable art still offers music controls. Trending, new and popular music occupy the primary column, with genres and artists alongside at 80rem and above. |
| Discovery | Discover groups recommendations and catalog shelves in the listening column with taxonomy and artist discovery beside it on wide displays. The recommendation query, explanation, pagination and playback controls are shared with M21. Narrow layouts retain normal document order and native shelf scrolling. |
| Profiles, Track Detail and Playlist Detail | Public artwork supplies a subdued background behind the existing portrait or cover, identity, metadata and actions. The same-origin image guard supplies decorative URLs. Private media keeps its existing authorized rendering path. Profile sections, track discussion, related music, playlist editing and collaborator roles retain their established behavior. |
| Player | Clicking or keyboard-activating the current artwork opens a named Now playing dialog. Large screens place the cover alongside identity and controls. Phones stack them. Play/pause, previous/next, repeat, shuffle, seek and volume use the same player provider and audio element as the dock. Buffering is visible. Escape restores focus to the artwork. |
| Search, Library, Account, notifications and Studio | These routes inherit the rail, responsive workspace, player and shared overlay treatment. Search retains its grouped results and return context. Library retains the shared-playlist shelf. These pages received shared-shell changes, rather than individual redesigns. |

The shared material uses one filtered plane per surface with a lit edge and a readable fill. Player and dialog use a 90% raised-surface fill, and the desktop rail uses 93%. Controls retain NOCTA's selected-state and focus tokens. Solid content rows and standard artwork cards let cover color carry the composition. An artwork-backed header uses a scrim and discards the image background for reduced transparency, increased contrast and forced colors. Existing motion and opaque-material fallbacks remain active. The change adds no animation package, fonts, network provider, backend API or native player.

## References

The supplied Listen now screenshot informed the rail, large covers and aligned dock. The supplied artwork-and-lyrics screen informed the expanded player's artwork/controls split. The SoundCloud desktop screenshot informed parallel browsing of music and creators. Earlier supplied Record Shelf frames showed a continuous shelf of covers and a transition into one selected record. NOCTA uses native shelves and direct selection, with no new scroll animation. No additional motion reference is outstanding.

The Apple Design Skill repository was reachable. Its skill text, the tracked NOCTA guide and the supplied visual material were available locally. The following live references each returned curl error 56, “CONNECT tunnel failed, response 403”. The SoundCloud live homepage and newsroom could not be independently reviewed.

- https://developer.apple.com/design/human-interface-guidelines/
- https://liquidglassdesign.com/
- https://motionsites.ai/
- https://motionsites.ai/?prompt=record-shelf
- https://soundcloud.com/
- https://soundcloud.com/company/newsroom/

Accessible reference: https://github.com/dickwu/apple-design-skill

## Screens and accessibility

[Before captures](../frontend/docs/screenshots/m24/before/) and [after captures](../frontend/docs/screenshots/m24/after/) contain 15 viewport screenshots each. Each pair uses the same route, client size and fixture family. The parent player capture shows the playing dock because the expanded view was introduced in M24.

| Size | Captured content |
|---|---|
| 1920 × 1080 | Home |
| 1600 × 900 | Discovery |
| 1440 × 900 | Home, Search, artist profile, Track Detail, Playlist Detail, player |
| 1280 × 800 | Search |
| 1024 × 768 | Discovery with labeled rail |
| 768 × 1024 | Home with capsule, light appearance |
| 430 × 932 | Search |
| 390 × 844 | Artist profile |
| 375 × 812 | Home, player |

Each after capture checked page width against the viewport and ran axe WCAG 2/2.1 A/AA rules. All 15 passed with reduced motion. Screens were captured in Chromium at normal zoom against local Django/PostgreSQL data. Playback captures required advancing audio before opening the dialog. Keyboard dialog opening, focus return, volume, pause/resume, settings and opaque fallback were also exercised. This evidence covers fixture artwork, including failures, and one light-appearance viewport. Physical-device testing, spoken screen-reader output, cross-engine rendering and production catalog latency remain unmeasured. A follow-up visual pass on Safari with real catalog artwork would complement these captures.

## Performance and local verification

The parent and feature were built with `npm run build -- --manifest`. The totals below walk static imports from index.html, count each JS file once and compress files individually with Node zlib. The initial minified increase was 2,076 bytes (0.42%). Existing deferred routes remain split.

| Initial JavaScript | M23 bytes | M24 bytes |
|---|---:|---:|
| Minified | 489603 | 491679 |
| Gzip | 146960 | 147415 |
| Brotli | 127834 | 128259 |

- `npm test -- src/features/{discovery,home,social,track,library,notifications,playback,studio} src/routes src/components` passed **105 tests in 12 files**. Coverage includes ticket renewal, authorization denial, stale responses, related music, collaboration permissions, preferences, artist highlights and search.
- `npx --no-install playwright test --config .m24-regress.mjs` passed **10 of 10** in a single Chromium worker using the repository's notifications fixture on port 8024 and the frontend on 5173. The temporary config selected the 1440px M21 Discovery, M22 artist overview, collaboration lifecycle and notification preference journeys, plus anonymous Range playback, signed-in related playback, queue continuity through deferred Library, M23 Search continuity and both new real-playback/listening.spec.js tests.
- `node .m24-capture.mjs before` and `node .m24-capture.mjs after` used temporary local Playwright tooling and Vite previews on 4174/4175. The final after run passed **15 of 15** capture and accessibility checks. An early harness invocation used a browser page without a separately created context, which axe rejected. The verified run used an explicit browser context.
- `npm run validate`, `npm run lint`, `npm run format:check`, `npm run contract:check`, the production build and Git whitespace checks were used for final verification. The API contract retains 135 operations.
- The M19 decoder checks were selected with `tests/test_audio_pipeline.py -k 'decoder_runtime_limits_and_timeout or decoder_rejects_oversized_probe_response or invalid_probe_fields_fail_closed'`. The direct host run passed nine parser cases, but its two nested Bubblewrap launches failed. The existing M19 local container runner exercised the same selection with the cached worker image and disposable PostgreSQL. All 11 selected cases passed in 5.67 seconds. Production cgroup enforcement remains the M19.1 operator verification item.
