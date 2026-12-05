# M41–M43 commit separation plan

The four independent implementation commits are complete. The documentation commit is the remaining planned commit. The original file ownership and staging analysis follows the execution record.

## Execution Record

| Milestone | Actual commit | Parent | Commit message |
| --- | --- | --- | --- |
| M41 | `3fa11a4f970018afbc84f33ae50471ae363ba322` | `7901bb998267d2a002f53366d9a92f36721b991a` | `feat(frontend): add artist profile editor` |
| M42 | `29508c258ef4314ccf60024fb8c520dd6dd9fddf` | `3fa11a4f970018afbc84f33ae50471ae363ba322` | `feat(frontend): add creator studio track discovery` |
| M42.1 | `f192dc76112b8651625d4443b6aff81a379c70df` | `29508c258ef4314ccf60024fb8c520dd6dd9fddf` | `fix: stabilize owned-track ordering and studio presentation` |
| M43 | `05e5f9c85bec5e0d445fb9fce6b9f02802787ee6` | `f192dc76112b8651625d4443b6aff81a379c70df` | `feat(library): add in-context playlist track picker` |

Each independent validation used an isolated export of the listed parent plus the exact staged milestone patch. The committed changes were checked against the reviewed candidate. These focused results are separate from the earlier combined integration totals of 96 frontend tests, 11 PostgreSQL tests, and eight distinct real-backend Chromium scenarios.

- **M41** — 31 focused frontend tests, three PostgreSQL tests, and one real-backend Chromium journey passed. [Frontend log](../../../nocta-m41-final.cIE8Oj/frontend.log) · [PostgreSQL and Chromium log](../../../nocta-m41-final.cIE8Oj/backend-browser.log)
- **M42** — 13 focused frontend tests and one real-backend Chromium journey passed. [Frontend log](../../../nocta-m42-final.x9aJ5R/unit.log) · [Chromium log](../../../nocta-m42-final.x9aJ5R/browser.log)
- **M42.1** — 13 focused frontend tests, three PostgreSQL tests, and five real-backend Chromium scenarios passed. [Frontend log](../../../nocta-m42-1-final.XVs9F0/unit.log) · [PostgreSQL log](../../../nocta-m42-1-final.XVs9F0/postgres.log) · [Chromium log](../../../nocta-m42-1-final.XVs9F0/browser.log)
- **M43** — 32 focused frontend tests, five PostgreSQL tests, and one real-backend Chromium journey passed. [Frontend log](../../../nocta-m43-final.w5CIml/unit.log) · [PostgreSQL log](../../../nocta-m43-final.w5CIml/postgres.log) · [Chromium log](../../../nocta-m43-final.w5CIml/browser.log)

The execution and integration evidence links resolve in this workspace. The evidence and uploaded briefs live outside the repository.

## Original repository state

- Checkout `/workspace/NOCTA-m40.77puut/repo`, branch `feat/frontend-m41-artist-profile-editor`, HEAD `7901bb998267d2a002f53366d9a92f36721b991a`.
- Preflight found 12 modified tracked files, 12 untracked files, and an empty index. The tracked diff was 477 insertions and 83 deletions. The original plan was the only addition during planning, bringing that inventory to 12 modified and 13 untracked.
- All 19 implementation and test files matched the integration manifest. All 100 files under the existing evidence directory matched the prior closure manifest. The integration results describe the original combined working tree.
- The [integration review](../../evidence/integration-m41-m43.nBU2wz/INTEGRATION_REVIEW.md), [pre-closure Git inventory](../../evidence/integration-m41-m43.nBU2wz/status-final.txt), [implementation hashes](../../evidence/integration-m41-m43.nBU2wz/working-tree.sha256), and [roadmap closure addendum](DEVELOPMENT_ROADMAP.md#local-product-milestone-closures) establish the file ownership below. The previous standalone checks and limits are recorded in the four closure records.

## Complete change ownership matrix

This matrix describes the original working-tree changes and the staging boundaries used for the implementation commits. “New” marks a file introduced in that tree, and “extend” marks changes by a later milestone.

| File | M41 | M42 | M42.1 | M43 | Documentation | Staging strategy |
| --- | --- | --- | --- | --- | --- | --- |
| `frontend/src/authentication/AuthPages.jsx` | Account editor, privacy-aware profile link, and dirty sign-out | — | — | — | — | Whole file in M41 |
| `frontend/src/authentication/ProfileEditor.jsx` | New editor, save, preview, discard, and session cleanup | — | — | — | — | Whole new file in M41 |
| `frontend/src/authentication/ProfileEditor.test.jsx` | New editor and account-switch tests | — | — | — | — | Whole new file in M41 |
| `frontend/src/services/api.js` | Allow image responses for avatar retrieval | — | — | — | — | Whole file in M41 |
| `frontend/src/styles/authentication.css` | Profile editor and responsive avatar row styles | — | — | — | — | Whole file in M41 |
| `frontend/tests/real-auth/profile-editor.spec.js` | New profile and stable-avatar-URL journey | — | — | — | — | Whole new file in M41 |
| `frontend/src/features/studio/Studio.jsx` | — | URL-backed search, sort, filter, pagination, and row return state | — | — | — | Whole file in M42 |
| `frontend/src/features/studio/Editor.jsx` | — | Validate return context, supply both return links, return after deletion | — | — | — | Whole file in M42 |
| `frontend/src/features/studio/UploadPanel.jsx` | — | Receive `returnTo` and use it in the inline link | Extend link with the underline class | — | — | Prop hunk plus edited link hunk in M42. Remaining link change in M42.1 |
| `frontend/src/styles/studio.css` | — | Search/filter layout, header return, small-screen wrap | Inline return-link underline | — | — | Select control styles in M42. Select underline in M42.1 |
| `frontend/src/features/studio/StudioTracks.test.jsx` | — | New tests for criteria, stale requests, pagination, and Overview | — | — | — | Whole new file in M42 |
| `frontend/tests/real-creator-studio/track-discovery.spec.js` | — | New original Studio browser journey | Extend with `draft` helper and Light/Dark cases | — | — | Reviewed M42-only new-file patch. Then stage the remaining extension in M42.1 |
| `apps/catalog/views.py` | — | — | Owned-track ordering filter and public-profile backend preservation | — | — | Whole file in M42.1 |
| `tests/test_tracks_playlists.py` | — | — | Imports and tied-timestamp regression | — | — | Whole file in M42.1 |
| `frontend/src/features/library/PlaylistDetail.jsx` | — | — | — | Permission-gated picker trigger and dialog state | — | Whole file in M43 |
| `frontend/src/features/library/PlaylistTrackPicker.jsx` | — | — | — | New catalog search, membership, append, and feedback dialog | — | Whole new file in M43 |
| `frontend/src/features/library/PlaylistTrackPicker.test.jsx` | — | — | — | New search, pagination, conflict, and validation tests | — | Whole new file in M43 |
| `frontend/src/styles/library.css` | — | — | — | Picker-specific layout and feedback styles | — | Whole file in M43 |
| `frontend/tests/real-social/playlist-track-picker.spec.js` | — | — | — | New real owner, editor, conflict, and playback journey | — | Whole new file in M43 |
| `docs/M41_ARTIST_PROFILE_EDITOR_CLOSURE.md` | — | — | — | — | New M41 closure | Whole new file in documentation commit |
| `docs/M42_MY_TRACKS_MANAGEMENT_CLOSURE.md` | — | — | — | — | New M42 closure | Whole new file in documentation commit |
| `docs/M42_1_MY_TRACKS_ORDERING_AND_PRESENTATION_CLOSURE.md` | — | — | — | — | New M42.1 closure | Whole new file in documentation commit |
| `docs/M43_PLAYLIST_TRACK_PICKER_CLOSURE.md` | — | — | — | — | New M43 closure | Whole new file in documentation commit |
| `docs/DEVELOPMENT_ROADMAP.md` | — | — | — | — | Closure addendum and four links | Stage the sole addendum hunk after reviewing it |
| `docs/M41_M43_COMMIT_PLAN.md` | — | — | — | — | Execution-aware commit plan | Include in the documentation commit |

## Original commit sequence analysis

The implementation staging instructions below describe the original plan. The execution record gives the actual commit subjects and parent relationships.

1. **M41.** Base is the verified HEAD. Stage the six M41 files as a unit so the Account import, editor, avatar response support, styles, and tests arrive together. This commit is expected to build independently.
2. **M42.** Sequence after M41 to retain the observed milestone order. The feature uses the existing owned-track API and has no hard dependency on M41 code. Stage the three M42-only files and the M42 portions of the three shared files. The commit is expected to build on its own parent and retain the original timestamp-tie limitation until M42.1.
3. **M42.1.** Requires M42 for the link's `returnTo` prop and the original browser spec. Stage both Python files and the remaining portions of the three shared files. The commit is expected to build with M42 as an ancestor. The new appearance tests and their UI change should land together.
4. **M43.** Stage the five M43 files as a unit. The picker uses catalog and playlist APIs already in the baseline. Its browser spec imports the existing tracked Creator Studio helper, rather than code added by M42. The commit is expected to build on its parent and requires no reordered dependency.
5. **Documentation — `docs: record M41 through M43 milestone closures`.** Stage the four closure records, the roadmap addendum, and this execution-aware plan. The records describe the verified local baseline and historical test evidence. Keep the external evidence directory outside the commit.

## Original shared-file separation guide

### UploadPanel

The original diff had a prop hunk near the component parameters and a mixed hunk near the end of the component. During future M42 staging, accept the `returnTo` prop hunk. At the link, use the patch editor in `git add -p -- frontend/src/features/studio/UploadPanel.jsx`. Keep the old line as the removal and replace the three added lines with this single added line.

```jsx
        <Link to={returnTo}>Return to My Tracks</Link>
```

The staged M42 version must contain the prop and dynamic target, with no `studio-upload-return` class. After M42, the remaining link change adds `className="studio-upload-return"` and wraps the JSX across lines. Stage that complete remaining hunk in M42.1. The prop and its use must be present in the same M42 commit as the `Editor.jsx` caller.

### Studio styles

The two original hunks were independently selectable with `git add -p -- frontend/src/styles/studio.css`.

- Stage the bottom block that starts with `.studio-track-controls` and ends with the mobile `47.99rem` media rule in M42. It includes `.studio-list-return`, which styles the header link added by M42.
- Leave the earlier `.studio-upload-return { text-decoration: underline; }` rule near `.studio-upload h2` for M42.1. This is the inline link class added to UploadPanel in M42.1.

### Studio browser spec

The file began untracked. The plan was to build an M42-only projection in temporary storage at the same relative path, `frontend/tests/real-creator-studio/track-discovery.spec.js`.

1. Retain the initial imports and the entire `creator track search, sort, pagination and editor return` test through its terminating `});`. In the helper import, remove only `draft`, leaving `confirm, login, python, visit`.
2. Leave the blank separator and all code starting at `for (const appearance of ['light', 'dark'])` in the working copy for M42.1. The suffix contains the 1440/375 × Light/Dark cases, artwork fixture, inline link and dialog checks, and Dark persistence. End the staged M42 file with a newline.
3. Review the projected file and compare it with the original working copy. From the temporary directory, generate a new-file patch with `git diff --no-index -- /dev/null frontend/tests/real-creator-studio/track-discovery.spec.js` and save it outside the checkout. Exit code 1 means the new-file diff was found. Inspect the header and every added line. The sole destination must be `b/frontend/tests/real-creator-studio/track-discovery.spec.js`.
4. Only when future staging is authorized, run `git apply --cached --check` with that reviewed patch in the original repository. If it passes, apply that same patch with `git apply --cached`. This preserves the full working file. In M42.1, review and stage the remaining helper import and test suffix as a tracked-file diff.

The separation restores the observed M42 behavior from the current diff and the integration inventory. The projected spec passed a JavaScript syntax check, and its single-file patch passed an apply check in scratch storage without using an index. The original plan used this logical split. Independent M42 validation later ran the original journey on the exact staged M42 tree.

## Original staging and verification procedure

Before each stage, verify the expected parent, an empty index, and the current working-file hashes. Stage whole files only by explicit paths from the matrix. For M42, perform the three partial operations above. For M42.1, inspect the residual shared-file diff before selecting it. Do not select the repository or a whole directory.

Before each eventual commit, review `git diff --cached --name-status`, `git diff --cached --check`, and the complete `git diff --cached`. Use `git show :<path>` on each staged shared file to confirm the entire indexed version. Inspect `git diff -- <shared-paths>` to verify that the later milestone changes are still in the working copy. Stop if the staged content, residual diff, or preserved hashes differ from the plan.

Test the actual candidate tree in a disposable export containing the intended commit and its ancestors. After an authorized local commit, an archive of that SHA supplies the exact source for verification without changing the branch or original worktree. Bring fixtures and dependencies into the isolated run as needed. Running checks in the original combined tree would still exercise later unstaged changes. Keep any new logs and screenshots separate from the recorded evidence and adjust existing runner paths to use the export.

| Tree | Focused checks |
| --- | --- |
| M41 | `ProfileEditor.test.jsx`, `authentication.test.jsx`, `api.test.js`, and `profile-editor.spec.js`. Run the three profile and avatar contract selectors from the integration check script against disposable PostgreSQL. |
| M42 | `StudioTracks.test.jsx`, Studio `data.test.js`, and the original navigation case in `track-discovery.spec.js`. Verify the owned-track search/filter/privacy contract. Keep the tied-timestamp assertion for M42.1. |
| M42.1 | Run `test_owned_tracks_created_at_ordering_breaks_ties_across_pages` and `test_profile_tracks_respect_profile_privacy_separately_from_track_visibility`. Run the four appearance cases in `track-discovery.spec.js`. Check Ruff and API artifact drift. |
| M43 | `PlaylistTrackPicker.test.jsx`, `library.test.jsx`, and `discovery.test.jsx`. Run the existing picker Chromium journey and the five playlist mutation and collaboration selectors from the integration check script. |
| Documentation | Check four roadmap links, closure verdicts, the staged path list, and whitespace. Application tests add no evidence for the documentation change. |

Check JavaScript validation and the production build on each exported implementation tree. After M43, compare the implementation bytes in the combined committed tree with the preserved 19-file manifest. For final integration, run the focused same-session browser scenario and the 139-operation contract check and build on the final tree. Reuse the same-tree 96 frontend, 11 PostgreSQL, and eight browser results where byte identity is established. Run the affected selectors again if the final tree differs or an isolated check exposes an interaction. [Exact verification selectors](../../evidence/integration-m41-m43.nBU2wz/checks.sh) · [Combined integration review](../../evidence/integration-m41-m43.nBU2wz/INTEGRATION_REVIEW.md)

## Risks and recommendation

The mixed UploadPanel hunk and whole-file addition of the browser spec are the two places where a default whole-file stage would mix milestones. The CSS hunks are mechanically separable. No implementation portion requires grouping across milestones when the intermediate shared-file versions above are used. M42.1 needs the prior M42 commit. The documented M42-only timestamp limitation and the later offset-pagination behavior under concurrent changes are distinct. Closure evidence remains local and does not change remote release status.

The four implementation commits are complete. The remaining documentation change is ready for its own staged review and requires separate commit authorization.
