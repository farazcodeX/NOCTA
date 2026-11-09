# NOCTA product requirements — Milestone 0

Status: architecture proposal for review, 2026-11-09. This milestone adds documentation only. It does not authorize Milestone 1 or certify production readiness. The supplied Milestone 0 brief is the available product authority; a separate master brief was not provided. Existing implementation is preserved.

## Workspace inspection

Baseline: `afbb253e30e4724ab5b4145009b287b0b85c5a49` on `main`. The workspace is **not empty**. It contains Python/Django code in `nocta/` and five applications in `apps/` (`accounts`, `catalog`, `audio`, `social`, `moderation`), migrations, 47 existing tests, PostgreSQL Compose services, a Dockerfile, an Nginx example, CI, VS Code settings, and helper scripts. `README.md` contains only `# pacman`. No frontend or `docs/` directory existed. No AGENTS.md was found in the workspace. Ignored `.env`, `.venv`, caches, and local media are development artifacts; do not commit them or their credentials.

Python is constrained to >=3.12,<3.14; dependencies are Django 5.2, DRF 3.16, SimpleJWT 5.5, PostgreSQL via psycopg 3, Pillow, django-filter, CORS headers, Gunicorn and drf-spectacular. `uv.lock` pins the environment; CI uses Python 3.12, uv 0.13.5, FFmpeg and PostgreSQL 17. Development uses console email, production requires Nginx media delegation. Tests use PostgreSQL, not SQLite. These are existing choices, not new installations required by this milestone.

Conflicts with the brief: code for later milestones already exists even though this brief asks for architecture before implementation. Keep it, audit it, and use the roadmap as acceptance gates rather than recreate it. Existing code has no upload-session API, normalized genre/tag catalog, role-based artist credits, notification model, listening analytics, object-storage adapter or production observability. None is represented as implemented here. A publish flag can currently be set without ready audio; the proposed release gate is stricter. These differences are tracked in the roadmap and database design.

## Vision and users

Start as a trustworthy personal music library: an owner can upload audio they are entitled to store, organize it, seek reliably, and keep it private. Evolve to a public creator/listener community without replacing identity, track IDs, storage keys or permission policy. Artist attribution never implies copyright ownership or edit permission.

| Persona | Main job | Success condition |
|---|---|---|
| Library owner | Store and organize personal recordings | Private uploads and playlists remain inaccessible to others |
| Creator | Publish and credit music | Verified account can publish processed music with accurate metadata |
| Listener | Find, play and save music | Search returns authorized content; seeking works without full download |
| Moderator | Resolve abuse and copyright complaints | Recorded decision hides content from every discovery and delivery surface |
| Operator | Recover and maintain the service | Failed jobs, unavailable storage and backup failures are observable |

SoundCloud-inspired patterns are creator profiles, track pages, waveform seeking, playlists, likes, reposts, follows and timed comments. They motivate user journeys, not a claim about SoundCloud's internal architecture. No scraping, imported copyrighted catalog or dependency on SoundCloud's API is proposed. Live SoundCloud help research was blocked by network policy; exact feature parity is not claimed. Official technology research and access limitations are recorded in [technical decisions](TECHNICAL_DECISIONS.md).

## Release scope and requirements

| ID | Stage | Requirement and acceptance evidence |
|---|---|---|
| P01 | First usable release | Registration, login, reset, email verification and deactivation; duplicate identities rejected case-insensitively; reset/suspension revoke sessions |
| P02 | First usable release | Owner profile and optional public profile; email/quota never appear in public serialization |
| P03 | First usable release | Track metadata (title, description, owner, credits, genre, tags, artwork), draft/published state and private-by-default visibility; owner-only writes |
| P04 | First usable release | Bounded verified-owner audio upload, asynchronous processing, status polling and explicit failed state; malformed input cannot create playable media |
| P05 | First usable release | Authorized MP3 delivery, HEAD, byte ranges and seeking; private audio cannot be fetched via a raw storage URL |
| P06 | First usable release | Ordered private/public playlists; no duplicate track or position; stale reorder returns 409 and never loses edits |
| P07 | First usable release | Personal library through owned-track/playlist filters; adding a private track to a public playlist never grants access to it |
| P08 | First usable release | Basic text search and public recent discovery; invisible tracks never leak through list/count/artwork/waveform/share endpoints |
| P09 | First usable release | Storage accounting, operator takedown/suspension, complaint intake, audit evidence and recoverable backups before public exposure |
| P10 | Full platform | Idempotent likes/reposts/follows, personal feeds, bounded timed comments; removal/access changes reflected in all read surfaces |
| P11 | Full platform | Playlist collaborators, artist discovery, related/popular/trending discovery with documented ranking and abuse controls |
| P12 | Full platform | Recipient-scoped notifications, read state and preferences; retries cannot create duplicate notifications |
| P13 | Later | Opt-in/minimized listening analytics, normalized taxonomy, richer creator credit roles and permission-approved profile claims |
| P14 | Later | Resumable direct uploads, multiple renditions, HLS, CDN edge authorization, recommendations and external search only after measured need |

React, frontend implementation, payments, subscriptions, advertising, DRM, label royalty accounting, live streaming, federation and recommendation ML are outside this backend phase. A download-control promise or guaranteed prevention of audio copying is outside scope.

## Product policy

- Private content is owner-only. A playlist collaborator may edit order and see the playlist but gains no independent permission to its private tracks. Public means discoverable only if published, active-owner, undeleted, not taken down; discovery additionally requires ready audio.
- Drafts can be edited and auditioned by their owner. Proposed publication requires verified owner and ready audio; unpublishing/private changes take effect on subsequent authorization. Moderation overrides visibility and ownership for playback.
- Track owner is the single administrative authority; credited artists are attribution. Collaborators only edit playlist membership, not its title, privacy or collaborator list.
- Initial limit proposals match existing defaults: 100 MiB original, one hour per upload, 1 GiB reserved storage per user. No unlimited storage promise. Exactly which bytes count is specified in [audio design](AUDIO_ARCHITECTURE.md).
- Deactivation hides public content and revokes sessions; it is not immediate erasure. Retention, erasure and copyright appeal timelines require a policy decision before public launch.

## Quality gates

Correctness: real PostgreSQL tests for constraints and locks; HTTP tests for upload-to-seek and permission transitions. Reliability: durable jobs, bounded retries, cleanup and backup restore drill. Performance targets are **proposed**, not measured: metadata p95 <300 ms at 20 requests/s on a declared deployment; 95% of five-minute audio jobs complete within two minutes with queue depth <10 on a declared worker. Load-test before treating these as service commitments. API errors must never return tokens, filesystem paths or decoder output.

## Blueprint map

Read [system architecture](SYSTEM_ARCHITECTURE.md), [database design](DATABASE_DESIGN.md), [API specification](API_SPECIFICATION.md), [audio architecture](AUDIO_ARCHITECTURE.md), [security and reliability](SECURITY_AND_RELIABILITY.md), [technical decisions](TECHNICAL_DECISIONS.md), [roadmap](DEVELOPMENT_ROADMAP.md) and [assumptions/open questions](ASSUMPTIONS_AND_OPEN_QUESTIONS.md). Together these are the nine required Milestone 0 deliverables. Proposed extensions require explicit approval and later migrations/code; this milestone stops at the blueprint.
