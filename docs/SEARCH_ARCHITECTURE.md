# Milestone 5 search decision

Use PostgreSQL simple-language full-text search with functional GIN indexes and
pg_trgm indexes for lowercase exact/prefix/substring and typo matches. Functional
indexes stay current on writes without a second catalog or stale search document.
Credit/owner candidates use SQL UNION against indexed public profiles, with EXISTS
used for the relevance bonus; private
playlist contents never enter search. No external engine, cache or broker is needed.

Public discovery applies visibility, published/ready state, takedown/deletion and
active public-owner policy before ranking and pagination. Owner-library queries
remain separate. Unified search uses SQL UNION ALL across typed public entities;
per-type relevance scores are deterministic heuristics, not learned probabilities.
Simple FTS supports multilingual tokens without English stemming. Query normalization
uses Unicode NFKC, lowercase and whitespace folding, <=200 characters/12 words.
Search accepts2+characters; empty query returns an empty page. Ranking: exact100,
prefix50, substring20, full-text rank plus trigram similarity, credit match10.
FTS rank weights heading A, description/biography D and other indexed fields B.
Ties use newest relevant timestamp then entity kind/UUID. Fuzzy trigram candidates
need >=3characters. Page-number pagination is deterministic for unchanged data;
concurrent writes can shift pages. No load-capacity claim is made.

Index inspection on3000 synthetic metadata tracks confirmed publication-index use.
The natural planner preferred scans/FK indexes for some text searches on this small
catalog. A separately labeled enable_seqscan=off diagnostic showed BitmapOr with
track_fts_gin and track_heading_trgm; this is index usability evidence, not a natural
production plan or a tuning setting applied by the application. Inspect larger,
representative data before assuming an index will always be selected. Index creation
is transactional/non-concurrent and can block writes; plan a production migration
window or DBA-managed concurrent rollout for a large existing catalog.
