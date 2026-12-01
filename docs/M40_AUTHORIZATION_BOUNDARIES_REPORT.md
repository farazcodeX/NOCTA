# M40 Authorization boundaries

M40 aligns artist-credit visibility across catalog reads and write responses. Staff role assignments now recheck the acting administrator, live session, MFA grant and target eligibility inside the mutation transaction.

## Baseline

The dedicated local worktree `/workspace/NOCTA-m40.77puut/repo` branches from M39 `f451f1dc8a88a55838f9230a93ab9c9e18afe12c`. Its parent is M37 `fc3a3879755427d1bd6962ee41af5b55402df8ea` and its tree is `381380fd235107292f8ce4de92badc09e14e7ae5`. The original M39 checkout was clean. The M39 report and the M38 branch and untracked report were verified and preserved. M38 kernel-level AppArmor enforcement remains an independent production release blocker.

## Surface inventory and authorization matrix

| Endpoint | Authentication | Object scope | Authorization mechanism | Mutation risk | Finding |
| --- | --- | --- | --- | --- | --- |
| `users/`, user detail, avatar and profile tracks | Public | Eligible public profile, viewer's own profile where supported | Active, private and moderation predicates with independent track policy | Read only | Existing profile privacy retained |
| `me/`, deactivation, logout and `me/sessions/` | Live JWT | Request principal and owned sessions | Principal-bound serializer and querysets, locked session operations, password confirmation for deactivation | Identity and session changes | Existing ownership, privilege-field and stale-profile regressions pass |
| `tracks/`, track detail, publication | Public reads, JWT writes | Eligible published/ready tracks or owner; owner mutation | `tracks_for`, locked track and actor, read-only owner field, publication and moderation checks | Metadata, credits and lifecycle | M40-02 applies consistent credit policy to filtering and mutation responses |
| Track audio metadata and upload/replace/cancel routes | Live JWT | Owner's track and upload session | Parent policy, owner check, session-owner lookup, version/lease checks in upload services | Replacement, quota and storage | Existing upload cross-account and concurrency cases pass |
| Playback ticket, stream, waveform, artwork, share | Live JWT for ticket, policy-gated media/share reads | Current visible object; stream capability when supplied | Re-evaluate visibility, verify ticket track, session and signature, apply protected media authorization before delivery | Ticket issuance | Existing playback and indirect media boundaries retained |
| `playlists/`, detail, artwork, shared library | Public or authorized reads, JWT writes | Public, owner or active collaborator according to parent policy | `playlists_for`, live membership and independent visibility of each nested track | Metadata and deletion owner-only | Access ends on revocation for private playlists. Public visibility persists by design |
| Playlist items and collaborator roster | Public/authorized items read; owner roster; JWT mutations | Owner/editor item operations; owner-only grants and revocations | Locked membership and parent checks, optimistic revision, eligible track query | Order, membership and access | Existing full PUT replacement contract retained, including hidden memberships. Incremental operations preserve hidden entries |
| Comments, likes, reposts, follows and feed | Public eligible reads or JWT per route | Track/profile policy, author or actor-owned interaction | Visibility-filtered reads, locked service operations and actor scoping | User interactions | Comment ownership, cross-account isolation and live visibility covered |
| Notifications and preferences | Live JWT | Recipient or caller only | Recipient predicates, current target visibility, scoped bulk writes and one preference row per caller | Read/dismiss and preferences | Existing cross-account and stale-target regressions pass |
| Private library, recently played and playback completion | Live JWT | Caller collections and bound playback session | Caller-filtered lists, current track eligibility, session/version binding and transactional removal | History and completion | Existing history isolation and stale eligibility regressions pass |
| Search, related tracks, recommendations and artist highlights | Public, or JWT for personalized routes | Public eligible objects; private inputs limited to caller | Shared visibility predicates before ranking/serialization | Read only | Reused artist prefetch policy without changing public discovery eligibility |
| Reports, complaints, appeals and restriction notices | Live JWT or scoped review token per route | Own reports, appeals, notices and claimant records | Request-principal queries, target visibility checks and service-level appeal ownership | Target intake and appeal submission | Existing role, ownership and restricted-review tests pass |
| Staff roles, MFA, case/action APIs, Django admin and media health | Live JWT plus applicable staff/permission/MFA, or admin session for Django admin | Server-side role and session checks; MFA devices scoped to user; media health uses staff gate | `StaffPermission`, service capability checks and secured admin boundaries | Privileged writes, privileged reads and audit | M40-01 reauthorizes role assignments under lock |

No conversation, reply, or separate saved-playlist API was present in the inspected route tables. The current library uses owned/shared playlists, likes/reposts and listening history. Public profile privacy and explicit track visibility remain separate product policies.

## Findings and fixes

**M40-01, P1 — stale authority on staff role assignment.** [StaffRoles](../apps/moderation/api.py#L611) authorized the request and validated target eligibility before acquiring a user lock. Its locked mutation relied on the earlier actor and target snapshots, even if the actor's privilege or session changed, or the target became a superuser. The endpoint now locks both account rows in primary-key order, rechecks current staff and superuser authority, validates and locks the live JWT session, and checks its MFA grant and the locked target's role eligibility before changing relationships. The valid assignment and audit flow is preserved. The post-fix regression coordinates validation and committed state changes on separate connections. Actor session revocation returns 401, loss of administrator privilege returns 403, and promotion of the target returns 400. Each leaves the target's groups, direct permissions and token version intact and emits no role-change audit event.

**M40-02, P2 — suspended credit visible through inconsistent catalog policy.** [TrackFilter](../apps/catalog/filters.py#L19) checked account activity and privacy but omitted the suspension predicate used by catalog detail. [TrackViewSet](../apps/catalog/views.py#L52) serialized the mutation result without reapplying the moderated artist prefetch. The filter and response use the same suspended-account exclusion as catalog and discovery reads. A synthetic credit is visible while eligible, omitted by the public and owner filters, detail and write response during suspension, and filterable again after the suspension ends. The stored attribution is preserved. Findings were established from source and verified with post-fix defensive tests.

## Verification

Disposable local PostgreSQL 17.12 used synthetic fixtures and a loopback-only published DB port. The runner removed its test containers and volumes. The initial focused check passed five cases on the changed paths and their positive staff assignment control.

```bash
bash ../evidence/run-focused.sh tests/test_tracks_playlists.py::test_suspended_artist_credit_uses_same_policy_for_filters_and_write_response tests/test_moderation_security.py::test_staff_role_change_rechecks_authorization_after_validation tests/test_moderation_security.py::test_role_changes_and_recovery_are_audited
```

The final PostgreSQL run recorded **221 passed**, 0 failed and 0 skipped in 56.60 seconds. Pytest and fixture teardown both exited 0. The runner executes `/workspace/NOCTA/.venv/bin/python -m pytest -q -p no:cacheprovider --basetemp ../evidence/pytest-tmp` with the selectors below.

```bash
bash ../evidence/run-focused.sh tests/test_tracks_playlists.py tests/test_m31_contract.py tests/test_discovery.py tests/test_moderation_security.py tests/test_playback_renewal.py tests/test_upload_concurrency.py tests/test_audio_pipeline.py::test_ownership_status_checksum_and_private_path_contract tests/test_security.py::test_avatar_and_artwork_permissions tests/test_auth_accounts.py::test_profile_permissions_public_fields_and_immutable_email tests/test_auth_accounts.py::test_stale_profile_update_does_not_restore_account_security_state tests/test_auth_accounts.py::test_session_listing_and_individual_ownership tests/test_auth_accounts.py::test_account_status_revokes_both_token_types tests/test_auth_accounts.py::test_registration_uses_manager_normalizes_and_protects_privileges tests/test_social_milestone.py::test_comments_lifecycle_units_and_idempotent_retry tests/test_social_milestone.py::test_notifications_ownership_read_bulk_dismiss_and_visibility tests/test_notifications_m8.py::test_deleted_targets_do_not_leak_stale_payloads tests/test_notifications_m8.py::test_preferences_defaults_strict_schema_and_independent_sessions tests/test_api_perimeter.py::test_only_validated_metadata_survives_before_django_security tests/test_api_perimeter.py::test_credential_checks_share_exact_postgresql_admission tests/test_api_perimeter.py::test_credential_limiter_storage_failure_stops_sensitive_work tests/test_api_perimeter.py::test_session_and_confirmation_budgets_are_isolated
```

`python manage.py check`, `python manage.py makemigrations --check --dry-run`, fresh `python manage.py migrate --noinput`, strict `python scripts/export_openapi.py --check`, Ruff lint and format checks on the seven changed Python files, and `git diff --check` passed. Full backend and frontend suites, real external email, deployment topology, production data and M38 kernel enforcement were outside this verification.

## Git and limits

Changed paths are `apps/catalog/filters.py`, `apps/catalog/policy.py`, `apps/catalog/views.py`, `apps/discovery/queries.py`, `apps/moderation/api.py`, `tests/test_moderation_security.py`, `tests/test_tracks_playlists.py` and this report. No API schema, migration, frontend or deployment configuration changed. The local branch is `feat/backend-m40-authorization-boundaries` with M39 as the direct parent of the implementation commit. All work was local. No push, pull request, merge, hosted CI, production connection, deployment or infrastructure provisioning occurred.

The role-assignment interleavings were verified for the changed endpoint. The run does not establish revocation ordering across every in-flight staff endpoint or deployed admin integration. Existing cache and signed-capability lifetimes still apply within the documented API contract. Production configuration and runtime authorization remain separate verification gates.
