# M10 Safety Center

Account links to Safety Center, with Overview, My reports, Restrictions and
Appeals. Signed-in listeners can report visible tracks, playlists, public
profiles and individual comments through contextual menus. Track rows in the
Library offer the same report action. The form uses the canonical reason set,
one verified target identifier, and server-confirmed feedback. Copyright
category reports collect their required contact email and rights statement.
Formal copyright intake requires separate approved policy and remains outside
this milestone. The activity DTO does not provide repost UUIDs, so the repost
report action is unavailable in the feed.

My reports shows owned, paginated records and detail. An open report offers a
withdrawal confirmation, with eligibility checked by Django against the
associated case. An ineligible response stops that attempt and leaves the
report as the server returned it.

Account restrictions and content restrictions have separate histories, with
real action IDs and timing. Moderated content is identified without an extra
fetch for names or artwork. Appeals use owned action IDs and the server decides
eligibility. Appeal history and detail use safe status DTOs. Current enforcement
continues to come from the restriction endpoints.

Restricted review is entered from sign-in. The restricted token exists in route
memory with its own TanStack Query cache. The client allowlist covers restriction
reads and appeal reads/writes. A 401 returns to review sign-in. Exit and route
departure discard the local credential and cancel and clear the associated
queries. Ordinary authentication is required to resume normal account access.
The review route presents no player or catalog controls.

Deployment uses the existing Django API and SPA routing for /safety and
/review-access. The backend contract and schema require no migration or
configuration changes. The frontend workflow includes a dedicated real
Safety Center integration job.

[Capability audit](M10_CAPABILITY_AUDIT.md) · [API mapping](M10_API_MAPPING.md) ·
[Design audit](M10_DESIGN_AUDIT.md) · [Release audit](M10_RELEASE_AUDIT.md)
