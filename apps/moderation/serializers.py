from django.contrib.auth import get_user_model
from rest_framework import serializers

from apps.catalog.policy import playlists_for, tracks_for

from .models import Report


class ReportSerializer(serializers.ModelSerializer):
    class Meta:
        model = Report
        fields = [
            "id",
            "track",
            "playlist",
            "account",
            "reason",
            "details",
            "contact_email",
            "rights_statement",
            "status",
            "created_at",
        ]
        read_only_fields = ["id", "status", "created_at"]

    def validate(self, attrs):
        targets = [name for name in ["track", "playlist", "account"] if attrs.get(name)]
        if len(targets) != 1:
            raise serializers.ValidationError("Provide exactly one target")
        name = targets[0]
        target = attrs[name]
        user = self.context["request"].user
        qs = {
            "track": tracks_for(user),
            "playlist": playlists_for(user),
            "account": get_user_model().objects.filter(is_active=True, private=False),
        }[name]
        if not qs.filter(pk=target.pk).exists():
            raise serializers.ValidationError("Target unavailable")
        if attrs.get("reason") == "copyright" and (
            not attrs.get("contact_email") or not attrs.get("rights_statement")
        ):
            raise serializers.ValidationError(
                "Copyright reports require a contact email and rights statement"
            )
        return attrs


class ResolutionSerializer(serializers.Serializer):
    action = serializers.ChoiceField(
        choices=["investigate", "dismiss", "resolve", "takedown", "suspend"]
    )
    note = serializers.CharField(max_length=10000)
