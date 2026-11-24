# Playlist collaboration and design checkpoint

## Design decisions before implementation

The supplied Apple Music screenshot moves from a playlist action to an identity
sheet, then to “Manage Collaboration” after the first membership exists. Use the
playlist's existing toolbar and a NOCTA SurfaceDialog. Put the playlist title,
one editor capability explanation, a grant field and removable people in reading
order. Use one material surface for the sheet. Distinguish removal by naming
the person in the action. Use NOCTA type, controls, spacing and focus rings.

The full 7.04-second desktop recording shows upright narrow sleeves aligned
on a horizontal ledge. In the first two seconds individual sleeves project
forward and sideways as the pointer crosses the shelf; dark discs and shadows
give depth. Around seconds 2–3 the row travels horizontally while the heading
and surrounding presentation remain in place. Around seconds 3–4 the other
sleeves clear, isolating the zigzag sleeve. Detail opens as a text/art split,
the object rotates edge-on to reveal its reverse, then the shelf returns in the
last second. Acceleration and settling are visible; exact easing, wheel/drag
input, DOM pinning, GPU cost and scroll triggers cannot be established from
pixels. The capture shows neither a mobile breakpoint nor vertical entry/exit
of the shelf in a scrolling page.

Use the shelf in Library's Shared view. Real artwork aligns over a ledge with
native horizontal overflow; keep titles readable, links independently focusable,
and let desktop pointer/focus lift the active cover. Mobile uses native touch
scroll. Reduced motion keeps static artwork. Omit the isolated flip and split
view: opening a playlist already navigates to a detail page. No pinning, new
animation dependency or motion in permission controls. Playlist detail keeps
its current hero and player, with relationship text derived from the API.
No additional creative reference is needed.

Applied the repository design guide, Apple Design Skill and mirrored HIG
layout, focus and accessibility guidance. Live Apple HIG, Liquid Glass Gallery
and the MotionSites record-shelf page returned proxy CONNECT 403. The supplied
video and screenshot were available independently.

## API audit and integration plan

Paths below are relative to /api/v1/. apps/catalog/views.py, policy.py,
serializers.py and services.py define the contract. The authenticated owner
can PUT or DELETE playlists/{id}/collaborators/ with a JSON user UUID.
Both return 204, including repeated grants and removals. Self, unknown or
inactive grant targets return 400; inactive memberships can still be removed.
The service locks the actor and parent and checks ownership and moderation.
Visible nonowners get 403; inaccessible/deleted parents get 404. A subsequent
private read requires live membership. Public access survives revocation,
while item editing does not.

Editors can edit items/order using revision-checked item endpoints; only the
owner edits metadata, deletes or manages access. Track visibility is independent.
The existing share endpoint returns metadata and does not confer membership.
GET playlists/{id}/ returns can_edit_items and visible track IDs. The items
collection returns individually filtered, paginated membership. The current
Library reads owned playlists from me/playlists/ and likes separately. The
public playlist index cannot identify an account's shared playlists efficiently.
No endpoint lists the members of a playlist.

Add two paginated reads using the existing membership: me/playlists/shared/
scoped to the authenticated editor and the existing catalog policy, and GET
playlists/{id}/collaborators/ scoped to the owner. Return a member UUID for
revocation and only a publicly visible username for display. Keep grants direct:
resolve an exact public username via users/{username}/ or accept a known UUID.
Keep query keys session- and playlist-specific; revalidate on focus, suppress
failed access data, and invalidate after confirmed writes. No migration,
invitation service, public token or new permission role.

## Delivered behavior and verification

The owner toolbar action switches from Collaborate… to Manage collaboration
when the fetched roster contains a member. The sheet accepts an exact public
username or known UUID. It serializes submissions, preserves failed input and
reports the server result. Member reads return a paginated list of
`{id, username}`, with a null username for a nonpublic profile. Shared Library
uses the standard playlist page and membership-filtered count. Both reads
require authentication. Private artwork uses the existing authenticated loader.

The Shared tab is addressable at `/library?view=shared`; returning from the
playlist restores it. The session boundary clears the query cache. Sensitive
reads also revalidate on focus and discard inactive results. Visible shared
collections and editor detail recheck every 30 seconds. An owner revocation
takes effect on the next backend request. There is no cross-account push signal
to erase already displayed pixels in an idle browser. Starting playlist playback
as a nonowner first rechecks the parent. Previously authorized playback of an
independently available track keeps the existing media authorization semantics.

From the repository root with the local PostgreSQL environment loaded:

```sh
.venv/bin/pytest -q tests/test_tracks_playlists.py -k 'collaboration or private_playlist_editor or shared_library'
.venv/bin/ruff check apps/catalog/{views,serializers}.py nocta/urls.py tests/test_tracks_playlists.py
.venv/bin/ruff format --check apps/catalog/{views,serializers}.py nocta/urls.py tests/test_tracks_playlists.py
.venv/bin/python scripts/export_openapi.py --check
.venv/bin/python scripts/export_api_reference.py --check
git diff --check
```

From frontend:

```sh
npm test -- src/features/library/library.test.jsx
npm run lint
npm run format:check
npm run contract:check
npm run build
CHROMIUM_EXECUTABLE_PATH=/usr/bin/chromium node --input-type=module -e "import {runIntegration} from './scripts/integration-backend.mjs'; await runIntegration({kind:'library',port:8017,config:'.m17-local.config.mjs'})"
```

The temporary browser config selected `tests/real-library` with
`grep: /collaboration lifecycle/`, one worker, system Chromium and Vite on
5197. The cases are included in the tracked Library browser suite. The initial
three browser checks stopped at the accessibility scanner's requirement for an
explicit second browser context. After correcting the harness, all three passed
at 375, 768 and 1440 pixels. Two independently authenticated sessions exercised
grant, Shared Library, detail, playback, removal, disappearance and backend
denial. The tests checked keyboard tab selection, dialog focus restoration,
touch target size, overflow, and axe on the sheet and shelf.

Eleven component tests and three PostgreSQL cases passed. Lint, formatting,
strict schema and 131 operation checks passed. Vite built successfully with a
572.61 kB minified JS chunk warning. Unrelated milestone, infrastructure and
full backend suites were outside the focused verification scope.
