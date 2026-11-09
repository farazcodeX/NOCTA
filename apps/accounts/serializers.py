from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.db import IntegrityError, transaction
from rest_framework import serializers
from rest_framework.exceptions import AuthenticationFailed
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer, TokenRefreshSerializer
from rest_framework_simplejwt.tokens import RefreshToken

User = get_user_model()


class ProfileSerializer(serializers.ModelSerializer):
    profile_url = serializers.SerializerMethodField()
    avatar_url = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = [
            "id",
            "username",
            "first_name",
            "last_name",
            "biography",
            "private",
            "profile_url",
            "avatar_url",
        ]
        read_only_fields = ["id", "username"]

    def get_avatar_url(self, obj) -> str | None:
        return f"/api/v1/users/{obj.username}/avatar/" if obj.avatar else None

    def get_profile_url(self, obj) -> str:
        return "/api/v1/users/" + obj.username + "/"


class MeSerializer(ProfileSerializer):
    from apps.catalog.serializers import validate_image

    avatar = serializers.ImageField(write_only=True, required=False, validators=[validate_image])

    class Meta(ProfileSerializer.Meta):
        fields = ProfileSerializer.Meta.fields + [
            "avatar",
            "email",
            "verified",
            "quota_bytes",
            "used_bytes",
        ]
        read_only_fields = ProfileSerializer.Meta.read_only_fields + [
            "email",
            "verified",
            "quota_bytes",
            "used_bytes",
        ]


class RegistrationSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, max_length=128)

    class Meta:
        model = User
        fields = ["id", "username", "email", "password"]
        read_only_fields = ["id"]

    def validate(self, attrs):
        attrs["username"] = attrs["username"].lower()
        attrs["email"] = attrs["email"].lower()
        validate_password(
            attrs["password"], User(**{k: v for k, v in attrs.items() if k != "password"})
        )
        if (
            User.objects.filter(username__iexact=attrs["username"]).exists()
            or User.objects.filter(email__iexact=attrs["email"]).exists()
        ):
            raise serializers.ValidationError("Username or email unavailable")
        return attrs

    def create(self, validated_data):
        try:
            with transaction.atomic():
                return User.objects.create_user(**validated_data)
        except IntegrityError:
            raise serializers.ValidationError("Username or email unavailable")


class LoginSerializer(TokenObtainPairSerializer):
    @classmethod
    def get_token(cls, user):
        token = super().get_token(user)
        token["version"] = user.token_version
        return token


class RefreshSerializer(TokenRefreshSerializer):
    def validate(self, attrs):
        token = RefreshToken(attrs["refresh"])
        # Check revocation under the same lock that serializes token rotation.
        with transaction.atomic():
            user = (
                User.objects.select_for_update().filter(pk=token["user_id"], is_active=True).first()
            )
            if not user or token.get("version") != user.token_version:
                raise AuthenticationFailed("Session revoked")
            return super().validate(attrs)


class ChallengeRequestSerializer(serializers.Serializer):
    email = serializers.EmailField()


class ChallengeConfirmSerializer(serializers.Serializer):
    token = serializers.CharField(max_length=128)
    password = serializers.CharField(required=False, max_length=128, write_only=True)


class LogoutSerializer(serializers.Serializer):
    refresh = serializers.CharField(max_length=4096)
