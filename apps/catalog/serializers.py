from django.contrib.auth import get_user_model
from rest_framework import serializers

from .models import Playlist, Track
from .policy import tracks_for


def validate_image(value):
    if value.size > 5 * 1024 * 1024 or value.image.width * value.image.height > 16000000:
        raise serializers.ValidationError("Image exceeds size or dimension limit")
    if value.image.format not in {"JPEG", "PNG", "WEBP"}:
        raise serializers.ValidationError("Use JPEG, PNG or WebP")
    return value


class TrackSerializer(serializers.ModelSerializer):
    duration = serializers.FloatField(source="audio.duration", read_only=True, default=None)
    audio_state = serializers.CharField(source="audio.state", read_only=True, default=None)
    owner = serializers.UUIDField(source="owner_id", read_only=True)
    artwork_url = serializers.SerializerMethodField()
    artwork = serializers.ImageField(write_only=True, required=False, validators=[validate_image])
    artists = serializers.PrimaryKeyRelatedField(
        many=True, queryset=get_user_model().objects.filter(is_active=True), required=False
    )

    class Meta:
        model = Track
        fields = [
            "id",
            "owner",
            "title",
            "description",
            "genre",
            "duration",
            "audio_state",
            "tags",
            "artists",
            "artwork",
            "artwork_url",
            "visibility",
            "status",
            "taken_down",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "taken_down", "created_at", "updated_at"]

    def get_artwork_url(self, obj) -> str | None:
        return f"/api/v1/tracks/{obj.pk}/artwork/" if obj.artwork else None

    def validate_tags(self, value):
        if (
            not isinstance(value, list)
            or len(value) > 20
            or any(not isinstance(t, str) or not t.strip() or len(t) > 40 for t in value)
        ):
            raise serializers.ValidationError(
                "Provide at most 20 nonempty tags, each at most 40 characters"
            )
        return sorted(set(t.strip().lower() for t in value))


class PlaylistSerializer(serializers.ModelSerializer):
    owner = serializers.UUIDField(source="owner_id", read_only=True)
    tracks = serializers.SerializerMethodField()
    artwork_url = serializers.SerializerMethodField()
    artwork = serializers.ImageField(write_only=True, required=False, validators=[validate_image])

    class Meta:
        model = Playlist
        fields = [
            "id",
            "owner",
            "title",
            "description",
            "visibility",
            "artwork",
            "artwork_url",
            "revision",
            "tracks",
            "created_at",
        ]
        read_only_fields = ["id", "revision", "created_at"]

    def get_artwork_url(self, obj) -> str | None:
        return f"/api/v1/playlists/{obj.pk}/artwork/" if obj.artwork else None

    def get_tracks(self, obj) -> list[str]:
        return [str(item.track_id) for item in getattr(obj, "visible_items", [])]


class ItemMutationSerializer(serializers.Serializer):
    revision = serializers.IntegerField(min_value=0)
    tracks = serializers.ListField(child=serializers.UUIDField(), max_length=1000, allow_empty=True)

    def validate_tracks(self, value):
        if len(value) != len(set(value)):
            raise serializers.ValidationError("Duplicate track IDs")
        if tracks_for(self.context["request"].user).filter(pk__in=value).count() != len(value):
            raise serializers.ValidationError("One or more tracks are unavailable")
        return value


class CollaboratorSerializer(serializers.Serializer):
    user = serializers.UUIDField()
