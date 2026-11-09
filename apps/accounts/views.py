from django.contrib.auth import get_user_model
from django.db.models import F
from drf_spectacular.utils import extend_schema, extend_schema_view, inline_serializer
from rest_framework import generics, permissions, serializers
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView

from .serializers import (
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

User = get_user_model()


class AuthMixin:
    permission_classes = [permissions.AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "auth"


class Register(AuthMixin, generics.CreateAPIView):
    serializer_class = RegistrationSerializer


class Login(AuthMixin, TokenObtainPairView):
    serializer_class = LoginSerializer


class Refresh(AuthMixin, TokenRefreshView):
    serializer_class = RefreshSerializer


class Me(generics.RetrieveUpdateAPIView):
    permission_classes = [permissions.IsAuthenticated]
    serializer_class = MeSerializer

    def get_object(self):
        return self.request.user


class Users(generics.ListAPIView):
    serializer_class = ProfileSerializer
    queryset = User.objects.filter(is_active=True, private=False).order_by("username")
    search_fields = ["username", "first_name", "biography"]
    ordering_fields = ["username", "date_joined"]


class UserDetail(generics.RetrieveAPIView):
    serializer_class = ProfileSerializer
    lookup_field = "username"
    queryset = User.objects.filter(is_active=True, private=False)


class ChallengeRequest(AuthMixin, generics.GenericAPIView):
    serializer_class = ChallengeRequestSerializer
    purpose = "reset"

    def post(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = User.objects.filter(
            email__iexact=serializer.validated_data["email"], is_active=True
        ).first()
        if user and (self.purpose != "verify" or not user.verified):
            issue_challenge(user, self.purpose)
        return Response({"detail": "If eligible, an email has been sent."}, status=202)


class VerifyRequest(ChallengeRequest):
    purpose = "verify"


class ChallengeConfirm(AuthMixin, generics.GenericAPIView):
    serializer_class = ChallengeConfirmSerializer
    purpose = "reset"

    def post(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        if self.purpose == "reset" and not data.get("password"):
            raise ValidationError({"password": "Required"})
        consume_challenge(data["token"], self.purpose, data.get("password"))
        return Response(status=204)


class VerifyConfirm(ChallengeConfirm):
    purpose = "verify"


class Logout(generics.GenericAPIView):
    permission_classes = [permissions.IsAuthenticated]
    serializer_class = LogoutSerializer

    def post(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            token = RefreshToken(serializer.validated_data["refresh"])
            if str(token["user_id"]) != str(request.user.pk):
                raise ValidationError("Token belongs to another account")
            token.blacklist()
        except TokenError:
            raise ValidationError("Invalid refresh token")
        # Deliberately revoke all sessions, including already-issued access tokens.
        User.objects.filter(pk=request.user.pk).update(token_version=F("token_version") + 1)
        return Response(status=204)


class Deactivate(generics.GenericAPIView):
    permission_classes = [permissions.IsAuthenticated]
    serializer_class = MeSerializer

    def post(self, request):
        if not request.user.check_password(request.data.get("password", "")):
            raise ValidationError("Password confirmation required")
        User.objects.filter(pk=request.user.pk).update(
            is_active=False, token_version=F("token_version") + 1
        )
        return Response(status=204)


accepted = inline_serializer(name="AcceptedEmail", fields={"detail": serializers.CharField()})
ChallengeRequest = extend_schema_view(post=extend_schema(responses={202: accepted}))(
    ChallengeRequest
)
VerifyRequest = extend_schema_view(post=extend_schema(responses={202: accepted}))(VerifyRequest)
for cls in [ChallengeConfirm, VerifyConfirm, Logout]:
    extend_schema_view(post=extend_schema(responses={204: None}))(cls)


class DeactivationSerializer(serializers.Serializer):
    password = serializers.CharField(write_only=True, max_length=128)


Deactivate.serializer_class = DeactivationSerializer
Deactivate = extend_schema_view(post=extend_schema(responses={204: None}))(Deactivate)
