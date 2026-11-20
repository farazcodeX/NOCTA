from django.shortcuts import get_object_or_404
from drf_spectacular.utils import extend_schema
from rest_framework import generics, permissions, serializers
from rest_framework.response import Response

from apps.catalog.models import Track
from apps.moderation.api import PrivateResponse, StaffPermission

from . import policy, services
from .terms import POLICY_VERSION
from .models import RightsDecision, TrackRightsRecord, UploadRightsDeclaration


class RightsAnswers(serializers.Serializer):
    composition_basis = serializers.ChoiceField(
        choices=[
            "original_work",
            "written_permission",
            "creative_commons",
            "public_domain",
            "other",
        ]
    )
    master_basis = serializers.ChoiceField(
        choices=["original_recording", "written_permission", "other"]
    )
    artwork_basis = serializers.ChoiceField(
        choices=[
            "none",
            "original_work",
            "written_permission",
            "creative_commons",
            "public_domain",
            "other",
        ]
    )
    performer_clearance_acknowledged = serializers.BooleanField()
    producer_clearance_acknowledged = serializers.BooleanField()
    third_party_material_acknowledged = serializers.BooleanField()
    attribution = serializers.CharField(max_length=2000, required=False, allow_blank=True)
    license_name = serializers.CharField(max_length=200, required=False, allow_blank=True)
    license_version = serializers.CharField(max_length=80, required=False, allow_blank=True)
    license_url = serializers.URLField(max_length=1000, required=False, allow_blank=True)
    source_url = serializers.URLField(max_length=1000, required=False, allow_blank=True)
    rights_holder = serializers.CharField(max_length=200, required=False, allow_blank=True)
    expires_on = serializers.DateField(required=False, allow_null=True)

    def validate(self, data):
        for field in (
            "performer_clearance_acknowledged",
            "producer_clearance_acknowledged",
            "third_party_material_acknowledged",
        ):
            if not data[field]:
                raise serializers.ValidationError({field: "This acknowledgement is required"})
        if "creative_commons" in (data["composition_basis"], data["artwork_basis"]):
            for field in ("license_name", "license_version", "license_url"):
                if not data.get(field):
                    raise serializers.ValidationError({field: "Specify the exact licence"})
        for field in ("license_url", "source_url"):
            if data.get(field) and not data[field].lower().startswith(("https://", "http://")):
                raise serializers.ValidationError({field: "Use an HTTP or HTTPS URL"})
        if data.get("expires_on"):
            data["expires_on"] = data["expires_on"].isoformat()
        return data


class AcceptedRightsSerializer(serializers.Serializer):
    policy_version = serializers.ChoiceField(choices=[POLICY_VERSION])
    accepted = serializers.BooleanField()
    answers = RightsAnswers()
    evidence_reference = serializers.RegexField(
        r"\A[A-Za-z0-9_-]{1,100}\Z", required=False, write_only=True
    )

    def validate_accepted(self, value):
        if not value:
            raise serializers.ValidationError("Accept the displayed declaration and terms")
        return value


class AmendRightsSerializer(AcceptedRightsSerializer):
    expected_record = serializers.UUIDField(allow_null=True)


class RightsPolicySerializer(serializers.Serializer):
    version = serializers.CharField()
    declaration_text = serializers.CharField()
    terms_text = serializers.CharField()


class OwnerRightsSerializer(serializers.ModelSerializer):
    class Meta:
        model = TrackRightsRecord
        fields = [
            "id",
            "version",
            "source",
            "policy_version",
            "declaration_text",
            "terms_text",
            "answers",
            "accepted_at",
        ]
        read_only_fields = fields


class OwnerRightsResult(serializers.Serializer):
    record = OwnerRightsSerializer(allow_null=True)
    status = serializers.CharField()


class StaffRightsSerializer(OwnerRightsSerializer):
    latest_decision = serializers.UUIDField(read_only=True, allow_null=True)

    class Meta(OwnerRightsSerializer.Meta):
        fields = [
            *OwnerRightsSerializer.Meta.fields,
            "previous",
            "media_version_id",
            "declaration",
            "latest_decision",
        ]
        read_only_fields = fields


class StaffDeclarationSerializer(serializers.ModelSerializer):
    class Meta:
        model = UploadRightsDeclaration
        fields = [
            "id",
            "upload",
            "version",
            "policy_version",
            "declaration_text",
            "terms_text",
            "answers",
            "accepted_at",
        ]
        read_only_fields = fields


class DecisionInput(serializers.Serializer):
    record = serializers.UUIDField()
    previous_decision = serializers.UUIDField(allow_null=True)
    kind = serializers.ChoiceField(choices=RightsDecision.Kind.choices)
    reason = serializers.CharField(max_length=10000)
    case = serializers.UUIDField(required=False)


class DecisionResult(serializers.ModelSerializer):
    class Meta:
        model = RightsDecision
        fields = ["id", "record", "kind", "created_at"]
        read_only_fields = fields


class OwnerRights(PrivateResponse, generics.GenericAPIView):
    permission_classes = [permissions.IsAuthenticated]
    serializer_class = AmendRightsSerializer

    def result(self, track, record):
        return Response(
            {
                "record": OwnerRightsSerializer(record).data if record else None,
                "status": policy.effective_status(track, record),
            }
        )

    @extend_schema(responses=OwnerRightsResult)
    def get(self, request, pk):
        track = get_object_or_404(Track, pk=pk, owner=request.user, deleted=False)
        return self.result(track, policy.current_record(track))

    @extend_schema(responses=OwnerRightsResult)
    def post(self, request, pk):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        expected = data["expected_record"]
        record = services.reattest(request.user, pk, data, str(expected) if expected else None)
        return self.result(record.track, record)


class StaffRightsBase(PrivateResponse, generics.ListAPIView):
    permission_classes = [StaffPermission]
    staff_permission = "review_copyright"
    filter_backends = []

    def track(self):
        return get_object_or_404(Track, pk=self.kwargs["pk"])


class StaffRights(StaffRightsBase):
    serializer_class = StaffRightsSerializer

    def get_queryset(self):
        from django.db.models import OuterRef, Subquery

        if getattr(self, "swagger_fake_view", False):
            return TrackRightsRecord.objects.none()
        decision = RightsDecision.objects.filter(record_id=OuterRef("pk")).order_by("-sequence")
        return (
            self.track()
            .rights_records.annotate(latest_decision=Subquery(decision.values("pk")[:1]))
            .order_by("-version")
        )

    @extend_schema(request=DecisionInput, responses={201: DecisionResult})
    def post(self, request, pk):
        serializer = DecisionInput(data=request.data)
        serializer.is_valid(raise_exception=True)
        decision = services.decide(request.user, pk, serializer.validated_data, request)
        return Response(DecisionResult(decision).data, status=201)


class StaffDeclarations(StaffRightsBase):
    serializer_class = StaffDeclarationSerializer

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return UploadRightsDeclaration.objects.none()
        return UploadRightsDeclaration.objects.filter(upload__track=self.track()).order_by(
            "-created_at", "-id"
        )
