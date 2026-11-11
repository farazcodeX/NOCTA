# Content enforcement and preservation

Case content actions are hide, quarantine and comments. Hide/quarantine exclude
tracks/playlists/comments/reposts from current user-facing access, including owner
catalog reads; comments only prevents new/edited track comments. Original user
visibility, publication and legacy taken_down state are preserved. Restore ends
only the selected record. Other active records continue to apply; expiry is a
live timestamp predicate. Unsupported target/action combinations are rejected.

Shared track policy gates detail, artwork, libraries, playlist items, shares,
waveform, new playback tickets and every streaming request. Public discovery and
social sources use the same exclusions; activity/notifications also recheck actor
suspension and individual comment/repost restrictions. No ticket overrides policy.
Nginx's internal location remains internal: Django emits X-Accel-Redirect only
after current authorization. A later HTTP Range request must authorize again.
Bytes delivered already, and an in-flight authorized response, cannot be recalled.

Evidence holds reference existing MediaVersion rows plus original owner/target
metadata. Source files stay in the existing private store; no evidence media URL
is exposed. Held versions cannot retire through cleanup; catalog/audio deletion
is rejected for held tracks. Replacements can proceed while the earlier version
is retained. Comments/reposts referenced by cases are preserved against user
removal. Holds currently have no automatic destructive retention or public release
operation: operations/legal must adopt and implement a reviewed release policy.
This conservative retention can consume storage and requires monitoring and
review against privacy obligations. Do not treat it as a legal retention policy.

New services reject restricted uploads and worker activation; worker decoding
isolation and storage path checks are unchanged. Existing storage/account ledgers
remain authoritative. Evidence queries do not grant playback permissions.
