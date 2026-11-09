"""Short-lived, track-scoped credentials for native browser audio requests."""

from django.contrib.auth import get_user_model
from django.core import signing
from rest_framework.authentication import BaseAuthentication
from rest_framework.exceptions import AuthenticationFailed

SALT = "nocta.playback.v1"
TTL = 60


class PlaybackTicketAuthentication(BaseAuthentication):
    def authenticate(self, request):
        token = request.query_params.get("ticket")
        if not token:
            return None
        try:
            data = signing.loads(token, salt=SALT, max_age=TTL)
            if data["track"] != str(request.parser_context["kwargs"]["pk"]):
                raise ValueError()
            user = get_user_model().objects.get(
                pk=data["user"], is_active=True, token_version=data["version"]
            )
        except (signing.BadSignature, ValueError, KeyError, get_user_model().DoesNotExist):
            raise AuthenticationFailed("Invalid or expired playback ticket")
        return user, None

    def authenticate_header(self, request):
        return "Bearer"
