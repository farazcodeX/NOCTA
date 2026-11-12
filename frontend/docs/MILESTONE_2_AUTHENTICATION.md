# Frontend Milestone 2 — Authentication and account access

## 1. Executive summary

Implemented functional account access in the existing React/JavaScript frontend:
registration, username sign-in, email verification/resend, password recovery/reset,
a verified account route, serialized rotating refresh and current-session logout.
No backend, deployment, CI, dependency or lockfile changes are required.

The real local Django browser lifecycle passed. This is development integration
validation, not evidence of deployed email delivery, production CORS or native
Safari keyboard behavior. The two external design sites remain blocked by the
cloud proxy, so their mandatory visual comparison is incomplete. Do not treat
that review requirement as fulfilled.

## 2. Initial repository audit

Initial checkout: branch `work`, commit
`622acad75d8ee1f6300ead49eaa8a3309f1a427b` (merge of frontend PR #13).
Fetched and inspected `origin/feat/nocta-react-javascript`; its tip was
`586758c3c1e57254b4ac0fcef3a1fda0f3e79fa6` (verify exact full base using
`git merge-base HEAD origin/feat/nocta-react-javascript` if remote refs advance).
The actual base SHA is also recorded by Git history. The frontend branch was an
ancestor of the starting checkout with no file differences. Created the dedicated
`feat/frontend-m2-authentication` branch directly from the fetched frontend tip.
The working tree was clean before implementation.

Read frontend README, architecture, tokens, route tree, fetch transport,
operation catalog, memory-only session store, Query defaults and DOM/browser tests;
read backend integration/account docs, serializers, configured password validators
and canonical OpenAPI. The frontend is JSX/JavaScript with React Router, Vite,
TanStack Query, CSS, Vitest and Playwright. No TypeScript was added.

The existing API transport already supports origin validation, safe JSON errors,
AbortSignal and bearer authorization. Reused it rather than introducing another
HTTP transport. Existing session credentials remain the single source of truth.
The old protected outlet checked only token presence; it now waits for `GET me/`.
Existing 22 unit tests and frontend check passed before changes; the onboarding
browser run had passed all 10 existing browser tests. No baseline failures found.

## 3. Authentication features

- Registration validates required fields, email, password length and confirmation;
  Django remains authoritative for username, similarity, common/numeric password,
  duplicate-account and all other business validation. Registration leads to a
  clearly announced account-created verification page; it does not fabricate login.
- Sign-in uses **username**, not email, and establishes an atomic token pair.
  Protected destinations are restricted to same-origin internal paths.
- Verification accepts a pasted email token and confirms with the real endpoint.
  Initial/resend email uses the documented resend endpoint and generic feedback.
  Resending replaces the previous challenge. The resend cooldown does not prevent
  confirming a received token. Invalid/expired/reused challenges get recovery copy.
- Recovery uses neutral email eligibility messaging; reset accepts the token and
  matching password confirmation, clears local credentials and directs to sign-in.
- Form locks prevent duplicate pending submissions; 429 honors `Retry-After` or a
  conservative 60-second fallback. Server field errors are plain text linked to
  inputs; arbitrary proxy/error HTML is never rendered.
- `/account` loads the server profile before showing protected details, displays
  verification status, and provides current-session sign-out.
- Startup begins anonymous because credentials are deliberately not persisted.
  A tab reload loses login. Revoked/expired sessions attempt one serialized refresh,
  then lose local access if refresh fails. Restricted/profile errors hide content.

## 4. Design implementation and review

Preserved the black/purple token system, sidebar, search placement, player and
navigation architecture. Account entry links replace unavailable account controls.
Desktop uses a quiet two-column account introduction and opaque focused form;
compact layouts use a single column with no nested decorative panels. Existing
materials remain on floating shell controls, rather than spreading blur over forms.
Primary submit uses the existing `action-accent` purple treatment.

Activated the Apple Design Skill by cloning and reading
`https://github.com/dickwu/apple-design-skill` at `/workspace/apple-design-skill`.
Read the skill and relevant guidance: accessibility, layout, typography, color,
iOS, cross-platform translation, onboarding, managing accounts, entering data,
text fields, buttons, modality, alerts, sheets, Liquid Glass and motion.
Applied `accessibility.md / Vision` (labels, linked errors, scalable text),
`accessibility.md / Mobility` (44px targets), `motion.md / Best practices`
(purposeful optional motion), and `liquid-glass.md / Review checklist`
(opaque content, limited functional glass and existing fallback preferences).
These are web translations, not claims of native iOS conventions or materials.

Inspected the approved iPhone Home image and actual generated desktop/mobile auth
screens. Review caught an unstyled primary action and a cooldown that blocked token
confirmation; both were corrected. Forms use existing semantic colors, focus rings,
16px inputs, appropriate autocomplete and password reveal controls. Feedback has
one brief opacity/transform entrance; the existing reduced-motion rule removes it.
Existing opaque/high-contrast material fallbacks remain intact. No new animation
library or design imagery was needed for this scoped extension.

Attempted all mandatory external URLs: liquidglassdesign.com (home and all three
specified gallery pages) and motionsites.ai. Each returned proxy CONNECT 403.
Saved additive domain requirements in the environment draft, preserving package
presets. The actual site visuals could not be studied or compared. No claims of
MotionSites-specific inspiration or fidelity are made. Review/save those domain
additions in environment settings to unblock that final design comparison.

Chromium Axe checks reported zero violations at 375, 393, 768 and 1440px. Browser
checks exercised password visibility, no horizontal overflow and reduced-motion
rendering. Actual screenshots were reviewed from temporary artifacts. Physical
keyboard navigation and focus behavior remain covered by the existing browser
suite; a physical iPhone/Safari virtual-keyboard review remains a manual check.

## 5. Backend integration

All paths below have `/api/v1/` prefix; operation IDs come from the existing
schema-derived JSON catalog. No endpoints or response fields were invented.

| Method/path                       | Payload                                  | Success                                        |
| --------------------------------- | ---------------------------------------- | ---------------------------------------------- |
| POST auth/register/               | username,email,password,password_confirm | 201 id,username,email                          |
| POST auth/login/                  | username,password                        | 200 access,refresh                             |
| POST auth/refresh/                | refresh                                  | 200 rotated access,refresh                     |
| POST auth/verification/resend/    | email                                    | 202 generic detail                             |
| POST auth/verification/confirm/   | token                                    | 204                                            |
| POST auth/password-reset/         | email                                    | 202 generic detail                             |
| POST auth/password-reset/confirm/ | token,password,password_confirm          | 204                                            |
| GET me/                           | none                                     | 200 owned profile with username,email,verified |
| POST auth/logout-current/         | no body                                  | 204                                            |

Unverified accounts may sign in; verification is not incorrectly imposed as a
login gate. Suspended/inactive credentials fail without inventing distinguishable
account-enumerating messages. Limited review-access/appeals, session inventory,
logout-all, profile editing and deactivation are outside this account-access scope.

## 6. Security review

Access/refresh pairs live only in memory. No credentials in localStorage,
sessionStorage, cookies, URL parameters, analytics or application logs. Verification
and reset tokens are pasted into inputs and sent in JSON bodies. Token/email
fixtures are read only by the local integration runner; the product never reads
console/file mail. React escapes field feedback and account details.

API fetch uses `credentials: omit` and an access bearer header. This backend has
no JWT HttpOnly cookie flow; ordinary API requests do not use Admin cookies or
Admin CSRF. Production still needs HTTPS, exact CORS and deployment CSP.

Refresh is single-flight for a captured token pair, rotates both tokens atomically
and retries the protected request once. A logout or replacement session prevents
a late rotation from restoring old credentials. Login/logout clear Query cache;
rotation preserves the current account's cache. Protected UI waits for the server
profile rather than trusting the mere presence of a token. Server authorization
remains authoritative. Local logout clears credentials immediately even if remote
revocation fails; that failure is disclosed, not claimed as confirmed revocation.
Memory tokens remain vulnerable to active XSS; no persistence mechanism was added.

## 7. Testing results

- Baseline `npm run check`: passed, 22 unit tests; contract 126 operations; build.
- Final `npm run check`: lint/source/format/contract checks, 37 unit/component tests
  in four files, and production Vite build. See Git validation performed before push.
- `CHROMIUM_EXECUTABLE_PATH=/usr/bin/chromium npm run test:e2e`: 10 existing browser
  tests passed, covering original shell/design, focus, keyboard, zoom and production
  exclusion of development samples. Test-generated tracked screenshots restored.
- `CHROMIUM_EXECUTABLE_PATH=/usr/bin/chromium node scripts/test-auth-backend.mjs`:
  five tests: one real Django lifecycle plus four responsive Axe/layout checks.
  Lifecycle covers anonymous protection, invalid registration, real registration,
  verification email/confirmation, invalid challenge, wrong credentials, sign-in,
  reload losing auth, logout, password recovery/reset and new-password sign-in.
- Unit fixtures separately cover single-flight refresh, failed refresh, logout vs
  rotation/login races, offline logout, unsafe return paths, password reveal, validation,
  linked errors, loading/duplicate blocking, neutral recovery and protected loading.
  These controlled-fetch tests are not represented as real backend integration.

The real runner requires the bootstrapped local PostgreSQL database and Python
`.venv`. It starts Django on port 8002 with an isolated file-email backend and
higher **process-local test throttles**, creates unique development accounts, runs
Playwright, stops its server and removes its private temporary mailbox. It forwards
browser API requests to Django without mocking responses. It does not validate
production email delivery, production throttle budgets or deployed CORS. It must
never run against a production database. No backend files are changed.

## 8. Changed files

| File under frontend/                       | Purpose                                                                       |
| ------------------------------------------ | ----------------------------------------------------------------------------- |
| src/authentication/client.js               | Reused transport, anonymous auth, refresh rotation, logout, safe return paths |
| src/authentication/useAccount.js           | Query-backed owned profile verification                                       |
| src/authentication/AuthPages.jsx           | Shared responsive forms, validation, password reveal, account UI              |
| src/authentication/AccessBoundary.jsx      | Server-verified protected outlet and safe sign-in redirect                    |
| src/authentication/authentication.test.jsx | Auth form and concurrency/security unit coverage                              |
| src/application/Environment.jsx            | Clear account cache across login/logout, preserve during rotation             |
| src/routes/route-tree.jsx                  | Auth pages and protected account route                                        |
| src/routes/routes.test.jsx                 | Anonymous redirect and server hydration tests                                 |
| src/layouts/ShellFrame.jsx                 | Working desktop account/sign-in entry                                         |
| src/features/home/Welcome.jsx              | Working compact account entry                                                 |
| src/styles/authentication.css              | Token-based desktop/mobile forms and feedback                                 |
| src/styles/reset.css                       | Import scoped account styles                                                  |
| playwright.auth.config.js                  | Separate real-backend browser target                                          |
| tests/real-auth/account.spec.js            | Real lifecycle and responsive accessibility checks                            |
| scripts/test-auth-backend.mjs              | Temporary local Django/mail integration runner                                |
| README.md                                  | Usage, origin configuration, security and test instructions                   |
| docs/ARCHITECTURE.md                       | Describe the implemented auth boundary alongside the foundation               |
| src/authentication/session.js              | Update credential boundary documentation                                      |
| docs/MILESTONE_2_AUTHENTICATION.md         | This engineering report                                                       |

No dependency or lockfile changes. Backend, CI, Docker and AppArmor remain unchanged.

## 9. Git information

Branch: `feat/frontend-m2-authentication`, based directly on the verified frontend
branch. No merge into main and no PR created. The implementation and report are
committed together; obtain the exact final commit with `git log -1 --format=%H`
(the report cannot embed its own cryptographic commit hash). Push targets the same
named branch on origin. Final validation checks working-tree cleanliness and that
remote branch SHA equals local HEAD. Publication is Git push, not application deployment.

## 10. Remaining work

Mandatory external Liquid Glass/MotionSites design comparison remains blocked by
proxy policy pending environment settings review/save. Native Safari keyboard,
real mail transport, production CORS/CSP and deployment verification remain manual
or infrastructure checks. Reload persistence requires a separately designed
HttpOnly-cookie/BFF architecture and cannot be supplied by the current contract.
No frontend-only cookie or persistent-token workaround was introduced.

## 11. Next milestone recommendation

Connect discovery and search to the existing operation catalog and Query policies,
with real empty/error/loading states. Keep playback/upload and profile editing as
explicitly scoped work. No next-milestone implementation is included here.
