from rest_framework.exceptions import AuthenticationFailed
from rest_framework_simplejwt.authentication import JWTAuthentication


class Authentication(JWTAuthentication):
    def get_user(self, token):
        user = super().get_user(token)
        if token.get("version") != user.token_version:
            raise AuthenticationFailed("Session revoked")
        return user
