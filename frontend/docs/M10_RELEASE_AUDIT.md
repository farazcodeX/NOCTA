# M10 release audit

Base is freshly fetched `origin/main` at `8d68c5a`, the merge commit for
M9 PR #25. The user confirmed 20 passing checks on the merge. The working tree
was clean before creating `feat/frontend-m10-safety-center`. The focused M9
replacement integration passed before authorization, including ready activation
and preservation of the previous version after rejection and failure.

[Implementation report](M10_REPORT.md) · [API mapping](M10_API_MAPPING.md) ·
[Design audit](M10_DESIGN_AUDIT.md)

The production scope is React routes, shared controls, styles and existing API
operations. Test fixtures live only in disposable databases. No migration,
dependency change or deployment setting is needed.

## Local verification

The frontend checks use `npm run check` from frontend. Backend schema checks use
`.venv/bin/python scripts/export_openapi.py --check` and
`.venv/bin/python scripts/export_api_reference.py --check`. Python checks use
`.venv/bin/python -m ruff check .` and `.venv/bin/python -m ruff format --check .`.

The full backend suite ran `python -m pytest --ds=nocta.settings.test -q -p
no:cacheprovider` in the existing secured CI image, using the disposable test
database created by pytest on local PostgreSQL. It passed 461 tests. The image
contains the same production backend source and tests because M10 changes only
frontend code and the isolated browser fixture script. Seccomp, Bubblewrap,
read-only root, capability drop and the worker resource limits were retained.
Local runs do not claim enforcement of the named hosted AppArmor profile.

Browser suites use `CHROMIUM_EXECUTABLE_PATH=/usr/bin/chromium` and the named
scripts in frontend. The final Safety Center suite used the same shared Django
lifecycle and Playwright suite with a temporary config on Vite port 5180 so it
could run alongside the existing regression jobs. The CI config uses the
ordinary Vite integration ports.

| Check                                                         | Local result |
| ------------------------------------------------------------- | ------------ |
| Frontend lint, formatting, API contract and production build  | Passed       |
| Frontend unit and component tests                             | 110 passed   |
| Python lint and formatting, OpenAPI and API reference exports | Passed       |
| Backend tests with PostgreSQL                                 | 461 passed   |
| Safety Center integration                                     | 10 passed    |
| Authentication integration                                    | 5 passed     |
| Discovery integration                                         | 11 passed    |
| Track integration                                             | 13 passed    |
| Playback integration                                          | 9 passed     |
| Library integration                                           | 2 passed     |
| Social integration                                            | 9 passed     |
| Notifications integration                                     | 10 passed    |
| Creator Studio integration                                    | 11 passed    |
| Shared browser shell                                          | 48 passed    |

The track regression exposed overflow in the contextual report control on a
375px viewport with text at 200%. The corrected control passed the full track
suite and the Safety Center keyboard flow at that size. The first notifications
run reached the shared fixture's six-second playback ticket rotation during an
uninterrupted-navigation assertion. The notifications fixture now uses the
configured ticket lifetime. The navigation assertion and production settings
are unchanged.

## GitHub verification

The implementation branch was pushed to GitHub and its remote head was verified.
PR creation returned `Forbidden` from both the GitHub GraphQL endpoint and the
REST `POST /repos/farazcodeX/NOCTA/pulls` endpoint. The Actions runs API also
returned `Forbidden` for this branch. The PR still needs to be opened and the
hosted checks are unverified. Local results are recorded above.

[Open a pull request against main](https://github.com/farazcodeX/NOCTA/compare/main...feat/frontend-m10-safety-center?expand=1)
