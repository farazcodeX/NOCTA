from django.contrib.auth import get_user_model
from rest_framework import serializers
from drf_spectacular.utils import extend_schema_field
from nocta.media_urls import image_url

from .models import Playlist, PlaylistItem, Track
from apps.social.summary import TrackSummary, TrackList
from .policy import tracks_for


ARTWORK_MAX_BYTES = 5 * 1024 * 1024
ARTWORK_MAX_PIXELS = 16000000


def validate_image(value):
    if (
        value.size > ARTWORK_MAX_BYTES
        or value.image.width * value.image.height > ARTWORK_MAX_PIXELS
    ):
        raise serializers.ValidationError("Image exceeds size or dimension limit")
    if value.image.format not in {"JPEG", "PNG", "WEBP"}:
        raise serializers.ValidationError("Use JPEG, PNG or WebP")
    return value


class ArtistIdentitySerializer(serializers.Serializer):
    username = serializers.CharField(read_only=True)
    id = serializers.UUIDField(read_only=True)
    name = serializers.SerializerMethodField()
    avatar_url = serializers.SerializerMethodField()

    def get_name(self, obj) -> str:
        return obj.get_full_name().strip() or obj.username

    def get_avatar_url(self, obj) -> str | None:
        return image_url("artist", obj.username, obj.avatar)


def visible_artists(track, user):
    # Both representations use the same already-prefetched, policy-filtered relation.
    return [
        artist
        for artist in track.artists.all()
        if artist.is_active and (not artist.private or artist.pk == user.pk)
    ]


class TrackSerializer(serializers.ModelSerializer):
    artist_details = serializers.SerializerMethodField()
    social = TrackSummary(source="*", read_only=True)
    duration = serializers.FloatField(
        source="audio.duration", read_only=True, allow_null=True, default=None
    )
    audio_state = serializers.CharField(
        source="audio.state", read_only=True, allow_null=True, default=None
    )
    owner = serializers.UUIDField(source="owner_id", read_only=True)
    artwork_url = serializers.SerializerMethodField()
    artwork = serializers.ImageField(write_only=True, required=False, validators=[validate_image])
    artists = serializers.PrimaryKeyRelatedField(
        many=True, queryset=get_user_model().objects.filter(is_active=True), required=False
    )

    class Meta:
        model = Track
        list_serializer_class = TrackList
        fields = [
            "social",
            "id",
            "owner",
            "title",
            "description",
            "genre",
            "duration",
            "audio_state",
            "tags",
            "artists",
            "artist_details",
            "artwork",
            "artwork_url",
            "visibility",
            "status",
            "taken_down",
            "created_at",
            "updated_at",
            "published_at",
        ]
        read_only_fields = ["id", "taken_down", "created_at", "updated_at", "published_at"]

    def get_artwork_url(self, obj) -> str | None:
        return image_url("track", obj.pk, obj.artwork)

    @extend_schema_field(ArtistIdentitySerializer(many=True))
    def get_artist_details(self, obj):
        return ArtistIdentitySerializer(
            visible_artists(obj, self.context["request"].user), many=True
        ).data

    def validate_artists(self, value):
        if len(value) > 20 or len(value) != len({artist.pk for artist in value}):
            raise serializers.ValidationError("Provide at most 20 distinct active artist IDs")
        user = self.context["request"].user
        if any(artist.private and artist.pk != user.pk for artist in value):
            raise serializers.ValidationError("Artist unavailable")
        return value

    def validate_genre(self, value):
        normalized = value.strip().casefold()
        if len(normalized) > 80:
            raise serializers.ValidationError("Genre exceeds 80 normalized characters")
        return normalized

    def to_representation(self, instance):
        result = super().to_representation(instance)
        user = self.context["request"].user
        result["artists"] = [str(artist.pk) for artist in visible_artists(instance, user)]
        return result

    def validate_tags(self, value):
        if (
            not isinstance(value, list)
            or len(value) > 20
            or any(not isinstance(t, str) or not t.strip() or len(t) > 40 for t in value)
        ):
            raise serializers.ValidationError(
                "Provide at most 20 nonempty tags, each at most 40 characters"
            )
        normalized = sorted(set(t.strip().lower() for t in value))
        if any(len(tag) > 40 for tag in normalized):
            raise serializers.ValidationError("Tag exceeds 40 normalized characters")
        return normalized


class PlaylistSerializer(serializers.ModelSerializer):
    can_edit_items = serializers.SerializerMethodField()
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
            "can_edit_items",
            "published_at",
            "tracks",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "revision", "created_at", "updated_at", "published_at"]

    def get_can_edit_items(self, obj) -> bool:
        user = self.context["request"].user
        return bool(
            user.is_authenticated
            and user.is_active
            and not obj.taken_down
            and not obj.deleted
            and obj.owner.is_active
            and (obj.owner_id == user.pk or getattr(obj, "viewer_is_editor", False))
        )

    def get_artwork_url(self, obj) -> str | None:
        return image_url("playlist", obj.pk, obj.artwork)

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


class PlaylistMemberSerializer(serializers.Serializer):
    id = serializers.UUIDField()
    username = serializers.CharField(source="public_username", allow_null=True)


class CollaboratorSerializer(serializers.Serializer):
    user = serializers.UUIDField()


class PlaylistItemSerializer(serializers.ModelSerializer):
    track = serializers.UUIDField(source="track_id", read_only=True)
    title = serializers.CharField(source="track.title", read_only=True)
    position = serializers.IntegerField(source="visible_position", read_only=True)

    class Meta:
        model = PlaylistItem
        fields = ["id", "track", "title", "position", "created_at"]
        read_only_fields = fields


class ItemEditSerializer(serializers.Serializer):
    revision = serializers.IntegerField(min_value=0)
    track = serializers.UUIDField()
    position = serializers.IntegerField(min_value=0, required=False)


class PublicationSerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=["draft", "published"])
