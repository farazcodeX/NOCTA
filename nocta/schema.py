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
