import logging

from django.contrib.auth import get_user_model
from django.db import transaction
from django.utils import timezone
from drf_spectacular.utils import extend_schema, extend_schema_view, inline_serializer
from rest_framework import generics, permissions, serializers
from rest_framework.exceptions import AuthenticationFailed, ValidationError
from rest_framework.response import Response
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView

from .serializers import (
    AuthSessionSerializer,
    EmptySerializer,
    ChallengeConfirmSerializer,
    ChallengeRequestSerializer,
    LoginSerializer,
    LogoutSerializer,
    MeSerializer,
    ProfileSerializer,
    RefreshSerializer,
    RegistrationSerializer,
)
from .services import consume_challenge, issue_challenge
from .models import AuthSession, AccountChallenge
from .sessions import SessionRefreshToken, revoke_all_sessions, revoke_session, session_id
from .throttles import AccountOperationThrottle, AccountProfileThrottle

User = get_user_model()
security_logger = logging.getLogger("nocta.account.security")
token_pair_response = inline_serializer(
    name="TokenPair",
    fields={"access": serializers.CharField(), "refresh": serializers.CharField()},
)
invalid_credentials = {"$ref": "#/components/schemas/NoctaError"}


class AccountResponseMixin:
    def finalize_response(self, request, response, *args, **kwargs):
        response = super().finalize_response(request, response, *args, **kwargs)
        response["Cache-Control"] = "no-store"
        return response


class AuthMixin(AccountResponseMixin):
    permission_classes = [permissions.AllowAny]
    throttle_classes = [AccountOperationThrottle]
    account_operation = "security"


class Register(AuthMixin, generics.CreateAPIView):
    account_operation = "register"
    identity_field = "username"
    source_scoped_identity = True
    serializer_class = RegistrationSerializer


class Login(AuthMixin, TokenObtainPairView):
    account_operation = "login"
    identity_field = "username"
    source_scoped_identity = True
    serializer_class = LoginSerializer

    @extend_schema(responses={200: token_pair_response, 401: invalid_credentials})
    def post(self, request, *args, **kwargs):
        try:
            response = super().post(request, *args, **kwargs)
        except AuthenticationFailed:
            security_logger.info("login_rejected")
            raise
        security_logger.info("login_succeeded")
        return response


@extend_schema_view(
    post=extend_schema(responses={200: token_pair_response, 401: invalid_credentials})
)
class Refresh(AuthMixin, TokenRefreshView):
    account_operation = "refresh"
    serializer_class = RefreshSerializer


class Me(AccountResponseMixin, generics.RetrieveUpdateAPIView):
    permission_classes = [permissions.IsAuthenticated]
    serializer_class = MeSerializer

    def get_throttles(self):
        return [*super().get_throttles(), AccountProfileThrottle()]

    def get_object(self):
        return self.request.user


class PublicUsers:
    def get_queryset(self):
        from apps.discovery.queries import public_profiles

        return public_profiles().order_by("username")


class Users(PublicUsers, generics.ListAPIView):
    serializer_class = ProfileSerializer
    queryset = User.objects.filter(is_active=True, private=False).order_by("username")
    search_fields = ["username", "first_name", "biography"]
    ordering_fields = ["username", "date_joined"]


class UserDetail(PublicUsers, generics.RetrieveAPIView):
    serializer_class = ProfileSerializer
    lookup_field = "username"
    queryset = User.objects.filter(is_active=True, private=False)


class ChallengeRequest(AuthMixin, generics.GenericAPIView):
    account_operation = "reset"
    identity_field = "email"
    serializer_class = ChallengeRequestSerializer
    purpose = "reset"

    def post(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = User.objects.filter(
            email__iexact=serializer.validated_data["email"], is_active=True
        ).first()
        if user and (self.purpose != "verify" or not user.verified):
            issue_challenge(user, self.purpose, public_request=True)
        return Response({"detail": "If eligible, an email has been sent."}, status=202)


class VerifyRequest(ChallengeRequest):
    account_operation = "verify"
    purpose = "verify"


class ChallengeConfirm(AuthMixin, generics.GenericAPIView):
    account_operation = "reset_confirm"
    account_rate_scope = "account_security"
    serializer_class = ChallengeConfirmSerializer
    purpose = "reset"

    def post(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        if self.purpose == "reset" and not data.get("password"):
            raise ValidationError({"password": "Required"})
        consume_challenge(data["token"], self.purpose, data.get("password"))
        security_logger.info(
            "password_reset_completed" if self.purpose == "reset" else "verification_completed"
        )
        return Response(status=204)


class VerifyConfirm(ChallengeConfirm):
    account_operation = "verify_confirm"
    purpose = "verify"


class AccountSecurityMixin(AccountResponseMixin):
    permission_classes = [permissions.IsAuthenticated]
    throttle_classes = [AccountOperationThrottle]
    account_operation = "security"
    account_scoped_operation = True


class Logout(AccountSecurityMixin, generics.GenericAPIView):
    """Legacy endpoint: intentionally retain account-wide logout behavior."""

    serializer_class = LogoutSerializer

    @transaction.atomic
    def post(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        User.objects.select_for_update().get(pk=request.user.pk)
        try:
            token = SessionRefreshToken(serializer.validated_data["refresh"])
            if str(token.get("user_id")) != str(request.user.pk):
                raise ValidationError("Token belongs to another account")
            token.blacklist()
        except TokenError:
            raise ValidationError("Invalid refresh token")
        revoke_all_sessions(request.user)
        return Response(status=204)


class LogoutCurrent(AccountSecurityMixin, generics.GenericAPIView):
    serializer_class = EmptySerializer

    @extend_schema(request=None, responses={204: None})
    def post(self, request):
        revoke_session(request.user, session_id(request.auth))
        return Response(status=204)


class LogoutAll(AccountSecurityMixin, generics.GenericAPIView):
    serializer_class = EmptySerializer

    @extend_schema(request=None, responses={204: None})
    def post(self, request):
        revoke_all_sessions(request.user)
        return Response(status=204)


class Sessions(AccountSecurityMixin, generics.ListAPIView):
    serializer_class = AuthSessionSerializer

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return AuthSession.objects.none()
        return AuthSession.objects.filter(
            user=self.request.user,
            token_version=self.request.user.token_version,
            revoked_at__isnull=True,
            expires_at__gt=timezone.now(),
        ).order_by("-created_at", "id")


class SessionDetail(AccountSecurityMixin, generics.GenericAPIView):
    serializer_class = EmptySerializer

    @extend_schema(responses={204: None})
    def delete(self, request, pk):
        revoke_session(request.user, pk)
        return Response(status=204)


class Deactivate(AccountSecurityMixin, generics.GenericAPIView):
    serializer_class = MeSerializer

    @transaction.atomic
    def post(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        locked = User.objects.select_for_update().get(pk=request.user.pk)
        if not locked.check_password(serializer.validated_data["password"]):
            raise ValidationError("Password confirmation required")
        locked.is_active = False
        locked.save(update_fields=["is_active"])
        revoke_all_sessions(locked)
        AccountChallenge.objects.filter(user=locked, consumed=False).update(consumed=True)
        return Response(status=204)


accepted = inline_serializer(name="AcceptedEmail", fields={"detail": serializers.CharField()})
ChallengeRequest = extend_schema_view(post=extend_schema(responses={202: accepted}))(
    ChallengeRequest
)
VerifyRequest = extend_schema_view(post=extend_schema(responses={202: accepted}))(VerifyRequest)
for cls in [ChallengeConfirm, VerifyConfirm, Logout]:
    extend_schema_view(post=extend_schema(responses={204: None}))(cls)


class DeactivationSerializer(serializers.Serializer):
    password = serializers.CharField(write_only=True, max_length=128, trim_whitespace=False)


Deactivate.serializer_class = DeactivationSerializer
Deactivate = extend_schema_view(post=extend_schema(responses={204: None}))(Deactivate)
