import math
from django.conf import settings
from rest_framework import serializers
from .models import Activity, Comment, Notification


class CommentSerializer(serializers.ModelSerializer):
    user = serializers.UUIDField(source="user_id", read_only=True)
    author = serializers.CharField(source="user.username", read_only=True)
    timestamp_ms = serializers.IntegerField(
        source="offset_ms",
        required=False,
        allow_null=True,
        min_value=0,
        max_value=9223372036854775807,
    )

    class Meta:
        model = Comment
        fields = [
            "id",
            "user",
            "author",
            "body",
            "timestamp",
            "timestamp_ms",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]

    def validate_body(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError("Comment text is required")
        return value

    def validate(self, data):
        if "timestamp" in data:
            value = data["timestamp"]
            if value is not None and (
                not math.isfinite(value) or value < 0 or value > settings.MAX_AUDIO_SECONDS
            ):
                raise serializers.ValidationError("Invalid timestamp")
            offset = round(value * 1000) if value is not None else None
            if "offset_ms" in data and data["offset_ms"] != offset:
                raise serializers.ValidationError("Timestamp units disagree")
            data["offset_ms"] = offset
        if "offset_ms" in data:
            data["timestamp"] = data["offset_ms"] / 1000 if data["offset_ms"] is not None else None
        return data


class ActivitySerializer(serializers.ModelSerializer):
    actor_name = serializers.CharField(source="actor.username", read_only=True)
    track_title = serializers.CharField(source="track.title", read_only=True, default=None)
    track_owner = serializers.UUIDField(source="track.owner_id", read_only=True, default=None)
    playlist_title = serializers.CharField(source="playlist.title", read_only=True, default=None)

    class Meta:
        model = Activity
        fields = [
            "id",
            "actor",
            "actor_name",
            "track",
            "track_title",
            "track_owner",
            "playlist",
            "playlist_title",
            "kind",
            "created_at",
        ]
        read_only_fields = fields


class NotificationSerializer(serializers.ModelSerializer):
    actor_name = serializers.CharField(source="actor.username", read_only=True)

    class Meta:
        model = Notification
        fields = ["id", "actor", "actor_name", "kind", "track", "comment", "created_at", "read_at"]
        read_only_fields = fields
