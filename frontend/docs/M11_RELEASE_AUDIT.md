# M11 release audit

Branch `feat/frontend-m11-staff-moderation-console` was created from the
fetched M10 merge `0a7513c` with a clean working tree. The repository owner
confirmed 11 successful hosted checks on that merge, including Real Creator
Studio integration.

The release adds a protected staff console, additive staff response fields and
a dedicated real browser integration job. It requires no database migration
or new dependency. Canonical OpenAPI, final API reference and the frontend
operation catalog were reviewed and checked for drift.

## Local verification

| Check                                                               | Result     |
| ------------------------------------------------------------------- | ---------- |
| Frontend lint, formatting, operation contract and production build  | Passed     |
| Frontend unit and component suite                                   | 113 passed |
| Python lint and formatting, OpenAPI and API reference export checks | Passed     |
| Backend suite on PostgreSQL                                         | 462 passed |
| Real authentication integration                                     | 5 passed   |
| Real discovery integration                                          | 11 passed  |
| Real track integration                                              | 13 passed  |
| Real playback integration                                           | 9 passed   |
| Real library integration                                            | 2 passed   |
| Real social integration                                             | 9 passed   |
| Real notifications integration                                      | 10 passed  |
| Real Creator Studio integration                                     | 11 passed  |
| Real staff console integration                                      | 15 passed  |
| Real Safety Center integration                                      | 10 passed  |
| Shared browser shell                                                | 48 passed  |

The backend suite ran in the secured CI image with the current application and
tests mounted read-only. Browser integrations use Chromium and the existing
isolated Django and PostgreSQL lifecycle. The staff job uses the real Django
role groups and TOTP verifier with short-lived, disposable fixture credentials.
The staff fixture reduces the MFA window to 45 seconds for expiry coverage.
Trace, video and automatic failure screenshots are disabled in the staff job.
Evidence captures use synthetic records and empty credential fields.

The final staff suite covers permission isolation, real TOTP replay protection
and expiry, revision conflict recovery, case linking, separate copyright
enforcement, selected-action restoration, and the four appeal outcomes.
An early suspension check expected 401 before the suspension had ended. The
test now verifies 403 during enforcement and 401 for the prior JWT after the
action ends. Copyright and suspension fixtures use distinct track owners.

The Cloud Desktop skill reported an on-demand desktop with no desktop browser
control tool in this session. Browser walkthroughs ran against the real Django
instance in Chromium via Playwright, with visual inspection of the resulting
captures.

## GitHub verification

The branch was pushed and the remote commit verified. GitHub returned
`Forbidden` from the workspace's PR creation and Actions API requests.
[PR #27](https://github.com/farazcodeX/NOCTA/pull/27) is open. The supplied
[hosted run](https://github.com/farazcodeX/NOCTA/actions/runs/44615331997)
showed the staff integration passing and the Safety Center integration timing
out while waiting for a successful restricted-review response. The test now
targets the restricted-review form after navigation and asserts the POST's
status. The next [hosted run](https://github.com/farazcodeX/NOCTA/actions/runs/44616487408)
showed Safety Center and Staff Console passing. Creator Studio was cancelled
near the 15-minute job limit after eight of its eleven tests passed.
Creator Studio now has a 25-minute job budget and uses the FFmpeg already
installed in its secured Docker image. Hosted results for the budget change
are unverified.

[Milestone report](M11_REPORT.md)
