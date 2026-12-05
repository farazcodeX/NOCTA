# Account and profile API — implemented Milestone 2

Prefix `/api/v1/`; JSON unless avatar multipart. Public means no credential required; when a credential is supplied, existing generic views may validate it. U = active JWT-authenticated user with valid session. Generic202 email responses do not disclose eligibility. Error envelope stays `{error:{code,message,details}}`. Validation400, authentication401, permission403, unavailable object404, unsupported method405, throttle429 with Retry-After. Token strings below are placeholders, not live credentials.

## Complete inventory

| Method | Relative path | Permission / request | Success / validation |
|---|---|---|---|
| POST | auth/register/ | Public; username,email,password, optional password_confirm |201 `{id,username,email}`; malformed/duplicate identity, weak/mismatched password400; never sets privilege flags |
| POST | auth/login/ | Public; username,password |200 `{access,refresh}`; unknown/wrong/inactive401; case-insensitive username, not email login |
| POST | auth/refresh/ | Public with valid refresh; `{refresh}` |200 rotated pair; expired/reused/revoked/wrong-session401 |
| POST | auth/logout/ | U; `{refresh}` owned by caller |204 **legacy account-wide** logout; invalid/wrong-owner refresh400 |
| POST | auth/logout-current/ | U; no body |204 revoke current access-token session; other devices survive |
| POST | auth/logout-all/ | U; no body |204 revoke all caller sessions |
| POST | auth/verification/ | Public; `{email}` |202 generic; send only if eligible |
| POST | auth/verification/resend/ | Public; `{email}` |202 same policy; earlier live links retain their original expiry |
| POST | auth/verification/confirm/ | Public; `{token}` |204; malformed/expired/reused/wrong-purpose400 |
| POST | auth/password-reset/ | Public; `{email}` |202 generic for known/unknown/inactive |
| POST | auth/password-reset/confirm/ | Public; token,password, optional password_confirm |204; invalid token/password400; revokes all sessions |
| POST | auth/deactivate/ | U; `{password}` |204; wrong password400; disables account, revokes sessions/challenges |
| GET | me/ | U; none |200 own Profile plus email,verified,quota_bytes,used_bytes |
| PATCH | me/ | U; first_name,last_name,biography,private,avatar subset |200 own profile; invalid lengths/image400 |
| PUT | me/ | U; writable profile fields |200 own profile; existing serializer full-update behavior retained |
| GET | users/ | Public; bounded search/order/page |200 paginated public active profiles; no email search output |
| GET | users/{username}/ | Public; none |200 public profile; private/inactive/missing404 |
| GET | users/{username}/avatar/ | Public or self according to privacy |200 image bytes; missing/private404 |
| HEAD | users/{username}/avatar/ | Same policy as GET |200 headers/no body; missing/private404 |
| GET | me/sessions/ | U; page/page_size |200 paginated active owned sessions only, dates/id/current flag |
| DELETE | me/sessions/{id}/ | U; own UUID, no body |204; another owner's/missing session404; cannot assign ownership |

Public Profile: id,username,first_name,last_name,biography,private,profile_url,avatar_url. Existing field names remain; first/last names can serve a display identity. Username,email,verified,IDs,quota,is_active,is_staff,is_superuser,groups,permissions,token_version and passwords are not editable through profile JSON. Read-only/unknown fields remain ignored for compatibility; submitted user IDs never select the authenticated identity. No public email-change endpoint exists. Admin changes require re-verification and revoke sessions. Avatar accepts JPEG/PNG/WebP <=5MiB and<=16 million pixels through the existing image validator; no new media pipeline is added.

All auth/session/me responses have Cache-Control:no-store. Public profiles expose neither email nor sessions. Unverified accounts can authenticate and edit profiles but do not bypass existing creator/upload verification gates. Suspended/deactivated accounts cannot refresh or use old access tokens.

## Examples

Registration request (password strings are illustrative):

```json
{"username":"NightArtist","email":"artist@example.com","password":"A-long-example-password-54293","password_confirm":"A-long-example-password-54293"}
```

201 response:

```json
{"id":"cf6e9d16-9c20-4761-85ce-66d6f751a35a","username":"nightartist","email":"artist@example.com"}
```

Login request:

```json
{"username":"NIGHTARTIST","password":"A-long-example-password-54293"}
```

200 response, also used after `{refresh:"<current-refresh>"}` rotation:

```json
{"access":"<signed-access-token>","refresh":"<signed-refresh-token>"}
```

Use `Authorization: Bearer <access>` for protected endpoints. New access tokens carry sid/version; tokens issued before M2 require re-login. Refresh rotation retains the original session expiry; reuse401 does not terminate the winning device session automatically.

Email verification request/resend and password-reset request:

```json
{"email":"artist@example.com"}
```

202 response whether eligible or not:

```json
{"detail":"If eligible, an email has been sent."}
```

Public requests for the same account and purpose within one minute share one
delivery. A later resend leaves unexpired links usable. Successful confirmation
consumes all outstanding challenges for that purpose.

Confirmation: `POST auth/verification/confirm/` with `{token:"<email-token>"}` returns204. Password-reset confirmation:

```json
{"token":"<URL-safe-token-from-email>","password":"A-new-long-example-password-9842","password_confirm":"A-new-long-example-password-9842"}
```

A placeholder is not valid input: actual email tokens are64 URL-safe characters. Never pass a user ID or treat a JWT as a verification token. Both flows resolve the correct account from the stored challenge digest.

Own profile edit, `PATCH me/`:

```json
{"first_name":"Night","last_name":"Artist","biography":"Independent producer","private":false}
```

Public profile example:

```json
{"id":"cf6e9d16-9c20-4761-85ce-66d6f751a35a","username":"nightartist","first_name":"Night","last_name":"Artist","biography":"Independent producer","private":false,"profile_url":"/api/v1/users/nightartist/","avatar_url":null}
```

Session listing example:

```json
{"count":1,"next":null,"previous":null,"results":[{"id":"79ad6396-79ed-4f36-9c85-b04a80a9dd02","created_at":"2026-11-09T12:00:00Z","last_used_at":"2026-11-09T12:10:00Z","expires_at":"2026-11-16T12:00:00Z","current":true}]}
```

Delete that session to revoke it, or POST logout-current with no body. Subsequent requests with its access token return401. Logout-all revokes every device; legacy logout requires a valid owned refresh body and also revokes all. No raw JWT, jti digest, IP or device fingerprint appears in session lists.

Typical login failure:

```json
{"error":{"code":"authentication_failed","message":"Request failed","details":{"detail":"No active account found with the given credentials"}}}
```

## Compatibility and rate limits

Every existing operation remains routable. Added paths: logout-current,logout-all,verification/resend,me/sessions and owned session deletion. Registration response and token-pair shapes remain unchanged; password_confirm is optional. Additional maxlength validation, bounded token format, fixed issuer/audience, session checks and pre-M2 re-login are deliberate security changes. Own/public profile shapes are unchanged.

Shared auth20/hour and per-operation/identity limits both apply; see [authentication](AUTHENTICATION.md) for defaults and [development settings](DEVELOPMENT.md#milestone-2-account-configuration) for environment overrides. DRF's limits are approximate/cache-backed; configure trusted proxy count before using forwarded addresses. OpenAPI `/api/v1/schema/` describes actual methods, schemas and security; examples here do not invent future endpoints.
