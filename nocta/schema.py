from drf_spectacular.extensions import OpenApiAuthenticationExtension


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
    result.setdefault("components", {}).setdefault("schemas", {})["NoctaError"] = {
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
    for path, entry in result.get("paths", {}).items():
        for method, operation in entry.items():
            if method not in {"get", "head", "post", "put", "patch", "delete", "options"}:
                continue
            errors = ["400", "429", "500"]
            if any(item for item in operation.get("security", []) if item):
                errors += ["401", "403"]
            if "{" in path:
                errors += ["404"]
            if method in {"post", "put", "patch", "delete"}:
                errors += ["409"]
            if "/health/" in path or "/stream/" in path:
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
                            "429": "Rate limit exceeded; respect Retry-After",
                            "500": "Unexpected service failure",
                            "503": "Dependency or media unavailable",
                        }[status],
                        "content": {
                            "application/json": {
                                "schema": {"$ref": "#/components/schemas/NoctaError"}
                            }
                        },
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
