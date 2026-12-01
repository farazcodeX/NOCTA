from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.db import IntegrityError, transaction
from rest_framework import serializers
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer, TokenRefreshSerializer

from nocta.media_urls import image_url
from .models import AuthSession
from apps.social.summary import ProfileSummary, ProfileList
from .sessions import issue_session, rotate_session

User = get_user_model()


class ProfileSerializer(serializers.ModelSerializer):
    social = ProfileSummary(source="*", read_only=True)
    profile_url = serializers.SerializerMethodField()
    avatar_url = serializers.SerializerMethodField()

    class Meta:
        model = User
        list_serializer_class = ProfileList
        fields = [
            "social",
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
        return image_url("profile", obj.username, obj.avatar)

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

    def update(self, instance, validated_data):
        # A profile snapshot can predate a concurrent credential or privilege change.
        for field, value in validated_data.items():
            setattr(instance, field, value)
        if validated_data:
            instance.save(update_fields=validated_data)
        return instance


class RegistrationSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, max_length=128, trim_whitespace=False)
    password_confirm = serializers.CharField(
        write_only=True, required=False, max_length=128, trim_whitespace=False
    )

    class Meta:
        model = User
        fields = ["id", "username", "email", "password", "password_confirm"]
        read_only_fields = ["id"]

    def validate(self, attrs):
        confirmation = attrs.pop("password_confirm", None)
        if confirmation is not None and confirmation != attrs["password"]:
            raise serializers.ValidationError({"password_confirm": "Passwords do not match"})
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
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["username"] = serializers.CharField(max_length=150, write_only=True)
        self.fields["password"] = serializers.CharField(
            max_length=128, write_only=True, trim_whitespace=False
        )

    def validate(self, attrs):
        identifier = attrs["username"].strip()
        user = User.objects.filter(username__iexact=identifier).first()
        attrs["username"] = user.username if user else identifier.lower()
        return super().validate(attrs)

    @classmethod
    def get_token(cls, user):
        return issue_session(user)


class RefreshSerializer(TokenRefreshSerializer):
    refresh = serializers.CharField(max_length=4096)

    def validate(self, attrs):
        return rotate_session(attrs["refresh"])


class AuthSessionSerializer(serializers.ModelSerializer):
    current = serializers.SerializerMethodField()

    class Meta:
        model = AuthSession
        fields = ["id", "created_at", "last_used_at", "expires_at", "current"]
        read_only_fields = fields

    def get_current(self, obj) -> bool:
        token = self.context["request"].auth
        return bool(token and str(obj.pk) == token.get("sid"))


class EmptySerializer(serializers.Serializer):
    pass


class ChallengeRequestSerializer(serializers.Serializer):
    email = serializers.EmailField()


class ChallengeConfirmSerializer(serializers.Serializer):
    token = serializers.RegexField(r"^[A-Za-z0-9_-]{32,128}$", max_length=128)
    password = serializers.CharField(
        required=False, max_length=128, write_only=True, trim_whitespace=False
    )
    password_confirm = serializers.CharField(
        required=False, max_length=128, write_only=True, trim_whitespace=False
    )

    def validate(self, attrs):
        confirmation = attrs.pop("password_confirm", None)
        if confirmation is not None and confirmation != attrs.get("password"):
            raise serializers.ValidationError({"password_confirm": "Passwords do not match"})
        return attrs


class LogoutSerializer(serializers.Serializer):
    refresh = serializers.CharField(max_length=4096)
