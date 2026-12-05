from drf_spectacular.extensions import OpenApiAuthenticationExtension


def include_explicit_head(endpoints):
    """Include explicit HEAD handlers while leaving automatic HEAD aliases implicit."""
    head = [
        (path, regex, "HEAD", callback)
        for path, regex, method, callback in endpoints
        if method == "GET"
        and "head" in callback.cls.http_method_names
        and callable(getattr(callback.cls, "head", None))
    ]
    return [*endpoints, *head]


class JWTAuthenticationScheme(OpenApiAuthenticationExtension):
    target_class = "apps.accounts.authentication.Authentication"
    name = "jwtAuth"

    def get_security_definition(self, auto_schema):
        return {"type": "http", "scheme": "bearer", "bearerFormat": "JWT"}


class PlaybackTicketScheme(OpenApiAuthenticationExtension):
    target_class = "apps.audio.authentication.PlaybackTicketAuthentication"
    name = "playbackTicket"

    def get_security_definition(self, auto_schema):
        return {
            "type": "apiKey",
            "in": "query",
            "name": "ticket",
            "description": "Track-scoped playback capability, expires in 60 seconds; issued only after authorization.",
        }


class RestrictedReviewScheme(JWTAuthenticationScheme):
    name = "reviewJwtAuth"
    target_class = "apps.moderation.api.RestrictedAuthentication"


def document_errors(result, generator, request, public):
    """Document shared error envelopes without copying request-specific values."""
    schemas = result.setdefault("components", {}).setdefault("schemas", {})
    for schema in schemas.values():
        for field in schema.get("properties", {}).values():
            if field.get("nullable") and "type" not in field and "allOf" in field:
                # OAS 3.0 nullable applies only alongside an explicit type.
                field.pop("nullable")
                field["anyOf"] = [
                    {"allOf": field.pop("allOf")},
                    {"type": "object", "nullable": True, "enum": [None]},
                ]
    schemas["NoctaError"] = {
        "type": "object",
        "required": ["error"],
        "properties": {
            "error": {
                "type": "object",
                "required": ["code", "message", "details"],
                "properties": {
                    "code": {"type": "string"},
                    "message": {"type": "string"},
                    "details": {
                        "description": "Field errors, nested details, or a generic error string; never credentials."
                    },
                },
            }
        },
    }
    paths = result.get("paths", {})
    # These two existing DELETE actions consume the same body as a sibling method.
    # drf-spectacular omits bodies on DELETE even with an explicit request serializer.
    for path, sibling in (
        ("/api/v1/playlists/{id}/items/", "post"),
        ("/api/v1/playlists/{id}/collaborators/", "put"),
    ):
        entry = paths.get(path, {})
        if "delete" in entry and sibling in entry:
            entry["delete"]["requestBody"] = entry[sibling]["requestBody"]
    for path, entry in paths.items():
        for method, operation in entry.items():
            if method not in {"get", "head", "post", "put", "patch", "delete", "options"}:
                continue
            errors = ["400", "429", "500"]
            if any(item for item in operation.get("security", []) if item):
                errors += ["401", "403"]
            if "{" in path or (
                path != "/api/v1/discovery/taxonomy/"
                and any(
                    item.get("in") == "query" and item["name"] == "page"
                    for item in operation.get("parameters", [])
                )
            ):
                errors += ["404"]
            if method in {"post", "put", "patch", "delete"}:
                errors += ["409"]
            if operation.get("requestBody"):
                errors += ["413", "415"]
            if (
                path.startswith("/api/v1/auth/")
                or path
                in {
                    "/api/v1/review-access/",
                    "/api/v1/staff/mfa/",
                }
                or (path == "/api/v1/me/" and method in {"patch", "put"})
            ):
                errors += ["503"]
            for status in errors:
                operation.setdefault("responses", {}).setdefault(
                    status,
                    {
                        "description": {
                            "400": "Invalid request",
                            "401": "Missing, expired or revoked credentials",
                            "403": "Permission or current policy denied",
                            "404": "Resource unavailable",
                            "409": "State or revision conflict",
                            "413": "Request body exceeds the allowed size",
                            "415": "Unsupported request media type",
                            "429": "Rate limit exceeded; respect Retry-After",
                            "500": "Unexpected service failure",
                            "503": "Dependency or media unavailable",
                        }[status],
                        **(
                            {
                                "content": {
                                    "application/json": {
                                        "schema": {"$ref": "#/components/schemas/NoctaError"}
                                    }
                                }
                            }
                            if method != "head"
                            else {}
                        ),
                    },
                )
            for status, response in operation["responses"].items():
                response.setdefault("headers", {}).setdefault(
                    "X-Request-ID",
                    {
                        "schema": {"type": "string"},
                        "description": "Server-generated correlation identifier",
                    },
                )
                if str(status) == "429":
                    response["headers"]["Retry-After"] = {
                        "schema": {"type": "integer"},
                        "description": "Seconds before retry",
                    }
    return result
