# Technical decisions and research

Status: Milestone 0 recommendations for review. Existing code remains unchanged. Research date: 2026-11-09. A decision marked retained matches current implementation; proposed work is scheduled in the roadmap. No cost figures, capacity claims or provider benchmarks are fabricated.

## Decision register

| ID / decision | Proposed solution and suitability | Alternatives considered | Benefits / disadvantages | Scaling implication and review trigger |
|---|---|---|---|---|
| D01 Architecture (retain) | Django modular monolith with domain apps and a separate worker process; shared schema and release | Microservices, serverless per endpoint | Simple transactions/deployment; domain coupling requires discipline | Split only on measured independent resource/team/security need, not anticipated popularity |
| D02 Runtime (retain) | Python 3.12, Django 5.2, DRF 3.16, PostgreSQL17; frozen uv lock and CI uv0.13.5 | SQLite, nonrelational primary store, unpinned latest | Matches confirmed stack, relational integrity; PG service needed for local tests | Track supported releases and benchmark upgrades; SQLite cannot validate PG locking behavior |
| D03 App boundaries (retain/extend) | accounts/catalog/audio/social/moderation; notifications later; analytics optional | One giant app, service per feature | Clear ownership and incremental extension; cross-app services must avoid circular imports | Keep visibility policy centralized, jobs referencing stable IDs; notifications consume outbox |
| D04 Transactions (retain) | Explicit short atomic blocks, row locks, unique/CHECK constraints, fixed lock ordering | Broad request-wide transactions, optimistic-only accounting | Protects quota/order races; locks can contend or deadlock | Monitor lock wait/connection counts; bounded retries and indexed lookups before extra infra |
| D05 Auth (retain) | JWT pair, refresh rotation/blacklist, account token_version; Django session+CSRF for admin | Session-only public API, opaque token service, OAuth server now | Supports independent future client and immediate account-wide revocation; per-request user lookup and refresh table cleanup cost | Cache only with safe invalidation; future OAuth/social login needs explicit product/security decision |
| D06 Profiles/credits (retain then extend) | Profile fields on User; existing artist M2M now, TrackCredit role/acceptance model later | UserProfile now, separate Artist identity service | No unnecessary split; current artist credits lack role/unclaimed identity | Add explicit credits migration when multi-creator claim workflow is approved |
| D07 API (retain) | DRF REST `/api/v1/`, generated OpenAPI, consistent error envelope and bounded page lists | GraphQL, RPC, unversioned APIs | Familiar contracts/testing; page-number lists can drift and become costly at large offsets | Introduce cursor pagination only with migration plan; no automatic v2 |
| D08 Storage (staged) | Private durable volume initially; AWS S3 target through adapter, R2 evaluated alternative | Database blobs, public bucket, self-hosted object cluster | Matches code, later separates host from bytes; initial host/capacity risk, provider access/cost unknown | Move before multi-host scaling; test Range/signatures/inventory, not just claimed S3 compatibility |
| D09 Processing (retain/harden) | FFprobe/FFmpeg, MP3 128k stereo44.1k, <=1000 peaks, separate no-network worker | Decode in HTTP, copy source only, HLS-first, managed transcoding | Compatible simple playback, deterministic derivative; CPU use/lossy output and decoder risk | Multi-rendition/HLS only for observed bandwidth/device requirements; resource isolation precedes public launch |
| D10 Queue (retain/harden) | PostgreSQL durable job table, SKIP LOCKED, lease/token fencing; add backoff and tools | Celery+Redis/RabbitMQ now, nondurable in-process threads | Atomic enqueue and no extra service; polling/table maintenance and custom retry tooling | Queue latency/claim load justifies broker after tuning; keep durable outbox and idempotency if broker introduced |
| D11 Delivery (retain then extend) | Nginx internal redirect after app auth; signed short grants with private object origin later | Django streaming in prod, public media, unconditional CDN caching | Bulk bytes bypass Python, good privacy control; shared volume and authorized-request load | CDN needs edge auth/cache key and takedown SLA review; R2 S3 signatures cannot simply move to custom domain |
| D12 Caching (retain initially) | DB cache for shared throttling, no private response cache | Per-process memory, Redis immediately | Shared state without infra; DB write load, approximate rate enforcement | Redis only after measured contention; keep authority in PG, hard abuse limits at ingress |
| D13 Search (retain then enhance) | Bounded substring/filter search; add PG full-text/trigram with query plans | Elasticsearch/OpenSearch immediately, external vector search | Operationally simple and visibility-safe; substring scans/ranking limited | FTS index/backfill before engine change; external index must delete/hide stale private docs and reauthorize hits |
| D14 Social/eventing (retain/extend) | Relational unique social edges, pull feed; notifications via transactional outbox with recipient dedup | Fan-out every feed write now, synchronous multi-channel sends | Easy correctness/privacy checks; pull-feed joins may grow | Precompute only on measured fan-out costs; recheck visibility on read even in projections |
| D15 Operations/testing (extend) | Real PG tests, FFmpeg integration, schema validation, structured logs, metrics, encrypted backup+restore | SQLite-only tests, log-only health, Kubernetes at launch | Exercises real dependencies, portable containers; operational work remains | Single-host Compose/staged managed DB first; orchestrator only when availability/team requirements justify |
| D16 Taxonomy/analytics (defer) | String genre+bounded JSON tags initially; opt-in minimal listening events later | Taxonomy service, per-request analytics warehouse | Small schema and less personal data; weaker taxonomy/reporting | Normalize or partition only with actual query/retention needs; no fabricated play counts |

## Official source research and findings

Direct official documentation-site requests returned proxy `403 Forbidden` for Django, DRF, PostgreSQL, FFmpeg, AWS, Cloudflare, RFC and SoundCloud help. Those pages were not read successfully. For important technology decisions the following **official source repositories** were successfully fetched and read instead; branches reflect the relevant supported version where available. Main/master/develop documents may describe newer capabilities than the installed runtime: verify version-specific behavior in implementation tests. Source links below are the pages actually read, not a claim of vendor certification.

| Source actually read | Finding used | Decisions |
|---|---|---|
| [Django 5.2 transactions](https://github.com/django/django/blob/stable/5.2.x/docs/topics/db/transactions.txt) | Explicit atomic blocks; keep transactions short; on_commit delays side effects until commit but does not create a durable external delivery guarantee | D04,D10,D14 |
| [Django 5.2 deployment checklist](https://github.com/django/django/blob/stable/5.2.x/docs/howto/deployment/checklist.txt) | SECRET_KEY/DEBUG/ALLOWED_HOSTS, HTTPS, untrusted media, backups and deployment checks need deliberate configuration | D08,D15; security gates |
| [DRF permissions](https://github.com/encode/django-rest-framework/blob/master/docs/api-guide/permissions.md) | Object permission checks do not automatically filter list querysets or protect creation; query filtering and create validation are required | D03,D07; permission precedence |
| [PostgreSQL17 concurrency](https://github.com/postgres/postgres/blob/REL_17_STABLE/doc/src/sgml/mvcc.sgml) | Read Committed alone does not serialize multi-statement invariants; explicit row locks, deadlock discipline and constraints matter | D02,D04 |
| [PostgreSQL17 SELECT](https://github.com/postgres/postgres/blob/REL_17_STABLE/doc/src/sgml/ref/select.sgml) | SKIP LOCKED gives an inconsistent general-purpose view but is suitable to avoid contention in queue-like tables | D10 |
| [FFmpeg CLI](https://github.com/FFmpeg/FFmpeg/blob/master/doc/ffmpeg.texi) | Explicit mapping/transcoding/metadata control; `-fs` output can exceed limit slightly, so verify actual bytes | D09; quota hardening |
| [FFmpeg protocols](https://github.com/FFmpeg/FFmpeg/blob/master/doc/protocols.texi) | Protocol whitelist restricts permitted protocols; it complements rather than replaces OS resource/network isolation | D09 |
| [Boto3 S3 presigned URLs](https://github.com/boto/boto3/blob/develop/docs/source/guide/s3-presigned-urls.rst) | Server-generated time-limited operation-specific URL delegates credential-holder access; signing alone is not a NOCTA authorization check | D08,D11 |
| [Cloudflare R2 presigned URLs](https://github.com/cloudflare/cloudflare-docs/blob/production/src/content/docs/r2/api/s3/presigned-urls.mdx) | Treat URLs as bearer tokens; S3 API domain only, not custom domains; PUT/GET/HEAD/DELETE supported, HTML-form POST not supported | D08,D11; direct upload blueprint |
| [SimpleJWT settings](https://github.com/jazzband/djangorestframework-simplejwt/blob/master/docs/settings.rst) | Lifetimes, refresh rotation and blacklist must be configured together; signing-key isolation and user authentication checks require care | D05 |

Product research is based on the supplied SoundCloud-inspired brief, not successful live verification of SoundCloud's current UI/help/API. Guessed SoundCloud source repository paths and an old AWS documentation path were unavailable and are not used as evidence. No undocumented internal architecture is attributed to SoundCloud. If exact parity is required, obtain access to current official product help before changing scope.

## Repository-to-target deltas

Keep these explicit to prevent treating a design as delivered behavior:

1. Existing Track status does not enforce ready-audio publication. Add service/serializer gate and tests later; retain draft owner audition.
2. Existing FFprobe runs synchronously; isolation, staged reservations and actual output accounting are required hardening.
3. Current filesystem API is tightly coupled to local keys; an adapter, provider tests and migration are needed before object storage.
4. Job leases/fencing exist; jitter/backoff, operator retries, cleanup scheduling and observability do not have a complete operational implementation.
5. Current DB cache/DRF throttles do not provide hard per-account bandwidth protection. Current SQL search is not a full-text engine.
6. Profile fields, JSON tags, M2M artists and playlist items are real; normalized taxonomy, TrackCredit, notifications, UploadSession, ListeningEvent and OutboxEvent are proposed.
7. Production settings require Nginx delivery but a complete deployed HTTPS ingress, backups, private media integration, migrations/cache-table release step and staff MFA are still release work.
8. Current report resolution uses broad is_staff; role-specific authority, appeals/reinstatement, evidence retention and audit immutability need policy and implementation.

Decision review should name the requirement, measured limit, operational cost, compatibility impact and rollback plan. Review is not permission to begin implementation; stop after Milestone 0.
