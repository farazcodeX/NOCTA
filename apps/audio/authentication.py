"""Short-lived capabilities bound to a real account authentication session."""

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core import signing
from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework.authentication import BaseAuthentication
from rest_framework.exceptions import AuthenticationFailed
from rest_framework_simplejwt.utils import get_md5_hash_password

from apps.accounts.authentication import Authentication
from apps.accounts.sessions import valid_session

SALT = "nocta.playback.v2"
TTL = 60  # Compatibility default; runtime expiry uses the bounded setting.


class PlaybackTicketAuthentication(BaseAuthentication):
    def authenticate(self, request):
        token = request.query_params.get("ticket")
        if not token:
            return None
        try:
            data = signing.loads(token, salt=SALT, max_age=settings.NOCTA_PLAYBACK_TTL)
            if data["track"] != str(request.parser_context["kwargs"]["pk"]):
                raise ValueError()
            user = get_user_model().objects.get(pk=data["user"], is_active=True)
            valid_session(data, user)
            if data["password"] != get_md5_hash_password(user.password):
                raise ValueError()
            if request.headers.get("Authorization"):
                authenticated = Authentication().authenticate(request)
                if (
                    not authenticated
                    or authenticated[0].pk != user.pk
                    or authenticated[1].get("sid") != data["sid"]
                ):
                    raise ValueError()
        except (
            signing.BadSignature,
            ValueError,
            KeyError,
            TypeError,
            DjangoValidationError,
            get_user_model().DoesNotExist,
        ):
            raise AuthenticationFailed("Invalid or expired playback ticket") from None
        return user, data

    def authenticate_header(self, request):
        return "Bearer"
