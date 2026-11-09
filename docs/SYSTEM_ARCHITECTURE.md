# System architecture

Status: proposed target, informed by existing backend at `afbb253`. Cross-reference [decisions](TECHNICAL_DECISIONS.md) for alternatives and sources. All unimplemented components below are explicitly marked.

## Modular monolith

Keep one Django deployment artifact and PostgreSQL database. Separate HTTP and audio-worker processes use the same versioned code and schema. Avoid service-to-service APIs until an independent scaling, security or ownership boundary justifies them. React is a future API consumer only.

```mermaid
flowchart LR
    Client[Future API consumers] --> Ingress[TLS ingress / Nginx]
    Ingress --> API[Django + DRF / Gunicorn]
    API --> PG[(PostgreSQL metadata + jobs)]
    PG <--> Worker[Separate FFmpeg worker]
    API --> PrivateMedia[(Private media volume initially)]
    Worker --> PrivateMedia
    Ingress --> PrivateMedia
    API -. later storage adapter .-> Object[(Private S3-compatible object storage)]
    Worker -. later .-> Object
    Ingress -. later authorized delivery .-> Edge[CDN / storage delivery]
```

| Module | Owns | Must not own |
|---|---|---|
| `nocta` | Settings, versioned URL assembly, common entity/pagination/error conventions, health and schema | Cross-domain business workflows hidden in settings |
| `accounts` | Custom User, profile, credential/session/challenge lifecycle, quota authority | Track authorization based only on artist credit |
| `catalog` | Track/playlist metadata, membership ordering, visible querysets, basic discovery | File decoding in request handlers |
| `audio` | Asset/job lifecycle, validated upload, quota reservation coordination, playback authorization integration, garbage collection | Public raw originals or moderation decisions |
| `social` | Likes, reposts, follows, comments and activity feed | Bypassing catalog visibility for counts/feed/search |
| `moderation` | Reports, staff decisions, audit trail and suppression | Unlogged mutation of legal evidence |
| `notifications` (proposed) | Recipient inbox, delivery preferences and outbox consumption | Becoming the source of truth for follows/likes |
| `analytics` (later) | Minimal listening events, retention and aggregates | Granting playback permission or billing royalties |

Do not split a `search` service now: catalog queries PostgreSQL, accounts handles user search, and policy filtering applies before ranking/counting. Shared policies remain named functions; imports must not trigger database or decoder activity.

## Request, state and transaction boundaries

1. Ingress terminates TLS, limits request size and trusts only configured proxy headers. Django authenticates bearer JWT or an admin session, parses bounded input, selects an authorized queryset, and checks write ownership.
2. Serializer validation checks shape and business rules. Services lock rows only for invariant updates: quota reservation, playlist reorder, challenge consumption, job claim and moderation transition. PostgreSQL constraints provide final race protection.
3. Reserve bytes and create AudioAsset + ProcessingJob in one transaction. Never invoke FFmpeg, SMTP or object storage while holding a row lock. Existing upload probes synchronously; move that work to a quarantined staging worker in a later milestone.
4. The PostgreSQL job row is durable in the same commit as the asset. Workers poll ready jobs and claim via `SELECT ... FOR UPDATE SKIP LOCKED`. `transaction.on_commit()` is suitable for optional wakeups, not as the only durable job record.
5. Storage writes are not database transactions. Use immutable attempt keys and a token-fenced final metadata commit. Record deferred deletion; reconcile abandoned staging files and unknown keys. Fail closed when media is missing.
6. Establish lock order (user → track → asset/job for user mutations); worker claims use short independent transactions, never wait for user rows while holding a claim transaction. Bound and retry transaction deadlocks, never retry an external effect without idempotency.

## Infrastructure by stage

| Concern | Initial development / first release | Growth trigger and proposed extension |
|---|---|---|
| Database | PostgreSQL 17, migrations, short transactions, B-tree FK/unique indexes | Pool connections when replicas/workers exceed connection budget; read replicas only for lag-tolerant public reads |
| Media | Private durable volume shared with worker and Nginx; internal redirect after permission check | Object-storage adapter before multiple hosts or storage exceeds operational capacity |
| Queue | Existing durable ProcessingJob table, bounded worker concurrency | Queue age breaches target despite worker capacity: inspect claims/indexes, then evaluate broker + durable outbox |
| Cache | Existing database cache for throttles; no authorization response caching | Redis for shared cache under measured DB contention; never use it as quota/session truth |
| Search | Existing bounded DRF substring search and filters | PostgreSQL weighted full-text/trigram indexes after query profiling; separate engine only for requirements PG cannot meet |
| Delivery | Authorized Nginx internal location, Range and HEAD | Private object storage and controlled signed delivery; CDN after privacy and revocation design is verified |
| Monitoring | Proposed structured logs, request IDs, job metrics and alerts | Hosted metrics/error aggregation; no user data in high-cardinality labels |

## Deployment and operations

Development: frozen uv install, private ignored `.env`, Compose PostgreSQL, `migrate`, `createcachetable`, Django runserver and `process_audio` in separate processes. Console email is development-only. Existing Docker Compose can run web/worker as well, but the Dockerfile's Gunicorn command **does not apply migrations or create the cache table**. Deployment must run these as a one-off release step. `cleanup_media` requires a scheduled invocation; no scheduler is configured today.

Production target: TLS ingress → non-root Gunicorn replicas; separate CPU/memory-limited non-root workers; private PostgreSQL with least-privilege application role; persistent private media; off-host encrypted database/media backups. Do not expose PostgreSQL, worker or internal media paths publicly. Initial local development database role may create test databases; production role must not be a superuser. Provision a separate migration role if needed. Admin sessions require CSRF, secure cookies and restricted staff access.

Readiness checks database connectivity plus required storage availability; liveness checks only process responsiveness. Current `/api/v1/health/` executes `SELECT 1`; it is not a full dependency health contract. Add separate health endpoints later without exposing diagnostics. Deploy schema changes using expand/backfill/contract, run migration jobs once, restart web/worker together as appropriate, and verify old workers understand queued job payloads before rolling updates.

## Testing and operational evidence

Current CI: Ruff lint/format, pytest with real PostgreSQL, migration drift check and validated drf-spectacular schema. Extend tests for parallel quota reservations, stale playlist revisions, lease expiry/fencing, storage reconciliation and cache/privacy changes. HTTP smoke must exercise real FFmpeg and seeking; its existing script assumes Docker web logs for email verification. No new backend behavior or load/restore results are asserted by this document.

Measure metadata latency, error rates, connections, query duration, queue oldest age, processing duration/failure code, free storage and cleanup backlog. Suggested initial alerts: oldest queued job >5 min, repeated processing failures, missing-media errors, backup age >24 h or low disk <20%. Validate thresholds in staging. Provision tracing only when needed; redact query strings, passwords, challenge tokens and playback tickets at ingress and application log boundaries.
