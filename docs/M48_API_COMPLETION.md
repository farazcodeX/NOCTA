# M48 — API completion and contract verification

M48 started on a clean `feat/m47-database-completion` checkout at
`e9d310d35b18deb15eec1ec9fa032c3f6e9db23a`. The branch is
`feat/m48-api-completion`. Implementation, generated contracts and
regression tests are in `39f4819a1b2d85b3d0fce6dcfd00534ef8ba7490`.
Commit `3f315a39389eceb2b169af0b41191a0118023518` makes the nullable
OpenAPI references explicit. The commit that adds this report is the final
verification commit. Its full SHA is available with
`git log -1 --format=%H -- docs/M48_API_COMPLETION.md`.

## Operation inventory and coverage

The original generated contract listed 139 operations. The routing review
found the explicit stream `HEAD` handler missing. The final contract lists
140 distinct operation IDs across 106 path templates. There are 101 operations that require credentials. The generated
reference is the complete method, path, authentication, request-media and
status inventory. The route test resolved each path and checked its method.
Version 1 remains the application API. The schema endpoint, router root,
DRF format aliases and framework-generated HEAD/OPTIONS are infrastructure
or aliases outside the operation count.

Baseline runtime instrumentation observed 1,344 requests matching 117
documented operations, with at least one successful response for 107. It
compared observed status codes and JSON response bodies to the generated
schema using Django's HTTP test client against PostgreSQL. The instrument
recorded operation IDs, status counts and mismatch categories. It recorded
neither request payloads nor response values.

The final run observed **1,527 requests** and at least one successful
response for **all 140 operations**. Every protected operation also
returned 401 when called without credentials. Final response comparison
flagged one 301 for HTTP-to-HTTPS redirection in the dedicated middleware
test. That response occurs before the liveness view runs. The liveness
operation itself returned the documented 200. No other observed status or
JSON response mismatch remained.

[Complete generated inventory](FINAL_API_REFERENCE.md) · [OpenAPI](openapi.json)

## Confirmed defects and corrections

| Priority | Observed behavior | Correction |
| --- | --- | --- |
| Medium | A non-finite duration filter passed validation. A blank search accepted invalid or out-of-range pages that populated searches rejected. | Search and Browse reject non-finite duration values with field-level 400 errors. Blank and populated searches share pagination and return 404 for invalid pages. |
| Medium | Login returned an undocumented JSON token pair. Login and refresh could return an undocumented 401. Body size and media-type rejection, bulk notification 404, review access denial, and account dependency 503 were missing from applicable declarations. | Documented token pairs and observed statuses using the existing envelopes. Bulk read still validates all notification IDs before changing read state. |
| Medium | Playlist item deletion returned 200 with a revision while OpenAPI described 204. The existing playlist item and collaborator DELETE requests require bodies, which the generator omitted. Staff enforcement returned 201 while the schema described 200. | Documented the actual statuses and request bodies. Playlist revision checks, collaborator permissions and staff policy remain in their existing handlers. |
| Medium | OpenAPI omitted the explicit stream HEAD operation. GET with missing playback bytes returned a legacy `detail` body, while the schema described the shared error envelope. Image responses were described as JSON. | Documented bodyless HEAD metadata, the existing GET 503 body and binary image media types without changing these wire responses. |
| Low | Draft track and waveform duration, initial upload version, and fields for the other object type in a feed entry could be null without a nullable contract. Search filters were typed as plain strings, and compatibility discovery filters were missing. | Aligned nullable fields and query types with actual serializers. Upload version and artist highlights explicitly allow a referenced object or null in OpenAPI 3.0. Documented existing compatibility filters and ordering options. |

The focused tests initially reproduced eight failing cases. The final
focused group covered positive and negative credential flow, protected
operations without credentials, private artwork, ownership-specific
moderation DTOs, staff MFA and permitted actions, and the stream 503 and
HEAD cases. Existing PostgreSQL regression tests exercised invalid and
revoked tokens, suspended users, account and resource isolation, collaborator
permissions, rate-limit admission, stale playlist ordering, upload retries,
idempotent social operations and conflicting database writes. M48 made no
database schema, worker confinement, or application frontend changes.
The regenerated frontend operation manifest is the only frontend path in
the change.

## Verification

Disposable local PostgreSQL reported version 17.12. Fresh bootstrap,
migration drift and clean migration-state checks passed. Strict OpenAPI,
API reference and generated client manifest checks passed. Repository-wide
Ruff lint and formatting passed.
A loopback WSGI HTTP smoke check exercised the served 140-operation schema,
readiness, missing-account credentials, and both corrected search cases.

```sh
python -m pytest -q -p no:cacheprovider tests/test_m48_contract.py \
  tests/test_m31_contract.py tests/test_api_foundation.py tests/test_api_perimeter.py
python manage.py check
python manage.py migrate --check
python manage.py makemigrations --check --dry-run
python scripts/export_openapi.py --check
python scripts/export_api_reference.py --check
ruff check
ruff format --check
npm --prefix frontend run contract:check
```

The focused pytest command returned **179 passed**. The previously existing
contract and perimeter tests returned **65 passed** on the M47 baseline.
The final worker-independent regression retained the M47 selectors:

```sh
worker_cases='formats_pipeline_and_seek or '\
'explicit_sessions_validate_real_formats or '\
'signature_or_decoder_rejects_invalid_media or '\
'corrupt_and_truncated_audio_are_never_ready or '\
'decoder_cannot_read_application_files_or_host_network or '\
'replacement_activation_and_failed_replacement_preserve_playback or '\
'transient_timeout_retries_keep_original or '\
'cleanup_protects_referenced_files or '\
'session_bound_tickets_revoke_immediately or '\
'waveform_resolution_is_configurable or '\
'superseded_failed_candidate_cannot_retry or '\
'decoder_runtime_limits_and_timeout or '\
'decoder_rejects_oversized_probe_response or '\
'resource_termination_retains_source or '\
'original_tampering_is_rejected_by_checksum or '\
'real_decoder'
python -m pytest -q -p no:cacheprovider tests \
  --ignore=tests/test_decoder_thread_budget.py \
  --ignore=tests/test_final_workflows.py \
  --ignore=tests/test_edge_cases.py \
  -k "not ($worker_cases)"
```

The coverage run added the local passive observer through `-p m48_observer`
and used an isolated `--basetemp` path. It left the application/test HTTP
behavior intact. Three modules were excluded at collection. The filter
excluded the same decoder-dependent cases as M47.

The final worker-independent run returned **736 passed, 31 deselected,
0 failed** in 130.85 seconds.

## Remaining risks and next milestone

Real decoder-dependent integration remains deferred. Local prepared-media
checks cover HTTP and permission behavior without validating new media
decoding, production delivery through Nginx, or a staged worker run. The
OpenAPI version remains 3.0. Some client generators ignore DELETE bodies
even when documented. NOCTA's existing client sends those JSON bodies
explicitly. The focused tests validate representative success and error
scenarios, with no claim that every optional filter, state transition or
response branch was tested on every route.

**Next milestone is M49 — Backend Finalization.** Verify the integrated
backend and its release configuration under the approved runtime, including
the outstanding worker-dependent end-to-end flows.
