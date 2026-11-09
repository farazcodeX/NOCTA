import math

from rest_framework import serializers

from .models import Activity, Comment


class CommentSerializer(serializers.ModelSerializer):
    user = serializers.UUIDField(source="user_id", read_only=True)

    class Meta:
        model = Comment
        fields = ["id", "user", "body", "timestamp", "created_at"]
        read_only_fields = ["id", "created_at"]

    def validate_timestamp(self, value):
        if value is None:
            return value
        track = self.context["track"]
        if (
            not math.isfinite(value)
            or value < 0
            or not hasattr(track, "audio")
            or value > track.audio.duration
        ):
            raise serializers.ValidationError("Timestamp must lie within the known audio duration")
        return value


class ActivitySerializer(serializers.ModelSerializer):
    class Meta:
        model = Activity
        fields = ["id", "actor", "track", "kind", "created_at"]
