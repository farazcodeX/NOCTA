from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework.exceptions import AuthenticationFailed
from rest_framework_simplejwt.authentication import JWTAuthentication


class Authentication(JWTAuthentication):
    def get_user(self, token):
        from .sessions import valid_session

        try:
            user = super().get_user(token)
        except (DjangoValidationError, ValueError, TypeError):
            raise AuthenticationFailed("Invalid session") from None
        valid_session(token, user)
        return user
