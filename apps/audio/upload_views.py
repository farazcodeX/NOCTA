from django.shortcuts import get_object_or_404
from drf_spectacular.utils import extend_schema, OpenApiParameter
from rest_framework import generics, permissions, serializers
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle

from . import uploads
from .models import MediaVersion, UploadSession
from .views import UploadSerializer
from apps.rights.api import AcceptedRightsSerializer, RightsPolicySerializer
from apps.rights import terms as rights_policy


class VersionSerializer(serializers.ModelSerializer):
    class Meta:
        model = MediaVersion
        fields = [
            "id",
            "state",
            "original_bytes",
            "sha256",
            "duration",
            "codec",
            "container",
            "sample_rate",
            "channels",
            "bitrate",
            "playback_bytes",
            "profile",
            "playback_metadata",
            "bit_depth",
        ]
        read_only_fields = fields


class UploadStatusSerializer(serializers.ModelSerializer):
    track_title = serializers.CharField(source="track.title", read_only=True)
    retries_remaining = serializers.SerializerMethodField()
    retry_allowed = serializers.SerializerMethodField()
    cancel_allowed = serializers.SerializerMethodField()

    def get_retries_remaining(self, obj) -> int:
        return max(0, uploads.MAX_EXPLICIT_RETRIES - obj.retries)

    def get_retry_allowed(self, obj) -> bool:
        return bool(
            obj.state == "failed"
            and obj.version_id
            and self.get_retries_remaining(obj)
            and obj.user.verified
            and not obj.track.taken_down
            and not obj.track.deleted
        )

    def get_cancel_allowed(self, obj) -> bool:
        return obj.state not in ["ready", "cancelled", "expired"]

    version = VersionSerializer(read_only=True)

    class Meta:
        model = UploadSession
        fields = [
            "id",
            "track",
            "track_title",
            "retries",
            "retries_remaining",
            "retry_allowed",
            "cancel_allowed",
            "state",
            "expected_bytes",
            "sha256",
            "expires_at",
            "error",
            "version",
        ]
        read_only_fields = fields


class InitiateSerializer(serializers.Serializer):
    expected_bytes = serializers.IntegerField(min_value=1)
    sha256 = serializers.RegexField(r"^[a-fA-F0-9]{64}$", required=False)
    replace = serializers.BooleanField(default=False)
    rights_declaration = AcceptedRightsSerializer(required=False, write_only=True)


class UploadBase(generics.GenericAPIView):
    permission_classes = [permissions.IsAuthenticated]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "upload"
    serializer_class = UploadStatusSerializer

    def finalize_response(self, request, response, *args, **kwargs):
        response = super().finalize_response(request, response, *args, **kwargs)
        response["Cache-Control"] = "private, no-store"
        return response

    def session(self):
        return get_object_or_404(
            UploadSession.objects.select_related("version", "track", "user"),
            pk=self.kwargs["pk"],
            user=self.request.user,
        )


class Initiate(UploadBase):
    serializer_class = InitiateSerializer

    @extend_schema(responses={201: UploadStatusSerializer})
    def post(self, request, pk):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        from apps.catalog.policy import tracks_for

        get_object_or_404(tracks_for(request.user), pk=pk)
        key = request.headers.get("Idempotency-Key")
        if key is not None and (not key.strip() or len(key) > 100):
            raise serializers.ValidationError("Invalid Idempotency-Key")
        session = uploads.initiate(
            request.user,
            pk,
            data["expected_bytes"],
            data.get("sha256", "").lower(),
            key,
            data["replace"],
            declaration=data.get("rights_declaration"),
        )
        return Response(UploadStatusSerializer(session).data, status=201)


class Status(UploadBase):
    def get(self, request, pk):
        return Response(self.get_serializer(self.session()).data)

    @extend_schema(responses={204: None})
    def delete(self, request, pk):
        self.session()
        uploads.cancel(request.user, pk)
        return Response(status=204)


class Content(UploadBase):
    serializer_class = UploadSerializer

    @extend_schema(
        request={"multipart/form-data": UploadSerializer}, responses=UploadStatusSerializer
    )
    def put(self, request, pk):
        self.session()
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            session = uploads.receive(request.user, pk, serializer.validated_data["file"])
        except (ValueError, OSError):
            raise serializers.ValidationError("Invalid or incomplete upload") from None
        return Response(UploadStatusSerializer(session).data)


class Complete(UploadBase):
    throttle_scope = "upload_complete"

    @extend_schema(request=None, responses={202: UploadStatusSerializer})
    def post(self, request, pk):
        self.session()
        return Response(self.get_serializer(uploads.complete(request.user, pk)).data, status=202)


class Retry(UploadBase):
    throttle_scope = "media_retry"

    @extend_schema(request=None, responses={202: UploadStatusSerializer})
    def post(self, request, pk):
        self.session()
        return Response(self.get_serializer(uploads.retry(request.user, pk)).data, status=202)


class PipelineHealthSerializer(serializers.Serializer):
    queued = serializers.IntegerField()
    processing = serializers.IntegerField()
    failed = serializers.IntegerField()
    worker_recent = serializers.BooleanField()


class PipelineHealth(generics.GenericAPIView):
    permission_classes = [permissions.IsAdminUser]
    serializer_class = PipelineHealthSerializer

    def get(self, request):
        from django.core.cache import cache
        from .models import ProcessingJob

        response = Response(
            {
                "queued": ProcessingJob.objects.filter(state="queued").count(),
                "processing": ProcessingJob.objects.filter(state="processing").count(),
                "failed": ProcessingJob.objects.filter(state="failed").count(),
                "worker_recent": bool(cache.get("nocta-media-worker")),
            }
        )
        response["Cache-Control"] = "no-store"
        return response


class UploadListFilters(serializers.Serializer):
    track = serializers.UUIDField(required=False)
    state = serializers.ChoiceField(
        choices=uploads.PENDING
        + ["ready", "failed", "rejected", "cancelled", "expired", "pending"],
        required=False,
    )


class MyUploads(UploadBase, generics.ListAPIView):
    filter_backends = []

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return UploadSession.objects.none()
        filters = UploadListFilters(data=self.request.query_params)
        filters.is_valid(raise_exception=True)
        rows = (
            UploadSession.objects.filter(user=self.request.user)
            .select_related("version", "track", "user")
            .order_by("-created_at", "-id")
        )
        if "track" in filters.validated_data:
            rows = rows.filter(track_id=filters.validated_data["track"])
        state = filters.validated_data.get("state")
        if state:
            rows = (
                rows.filter(state__in=uploads.PENDING)
                if state == "pending"
                else rows.filter(state=state)
            )
        return rows

    @extend_schema(
        parameters=[
            OpenApiParameter("track", str),
            OpenApiParameter(
                "state",
                str,
                enum=uploads.PENDING
                + ["ready", "failed", "rejected", "cancelled", "expired", "pending"],
            ),
        ]
    )
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)


class UploadSettingsSerializer(serializers.Serializer):
    max_audio_bytes = serializers.IntegerField()
    max_audio_seconds = serializers.IntegerField()
    max_pending_uploads = serializers.IntegerField()
    max_pending_jobs = serializers.IntegerField()
    max_artwork_bytes = serializers.IntegerField()
    max_artwork_pixels = serializers.IntegerField()
    upload_reserve_bytes = serializers.IntegerField()
    rights_policy = RightsPolicySerializer()


class UploadSettings(UploadBase):
    serializer_class = UploadSettingsSerializer

    @extend_schema(responses=UploadSettingsSerializer)
    def get(self, request):
        from django.conf import settings
        from apps.catalog.serializers import ARTWORK_MAX_BYTES, ARTWORK_MAX_PIXELS

        return Response(
            {
                "max_audio_bytes": settings.MAX_AUDIO_BYTES,
                "max_audio_seconds": settings.MAX_AUDIO_SECONDS,
                "max_pending_uploads": settings.NOCTA_MAX_UPLOADS,
                "max_pending_jobs": settings.NOCTA_MAX_PENDING_JOBS,
                "max_artwork_bytes": ARTWORK_MAX_BYTES,
                "max_artwork_pixels": ARTWORK_MAX_PIXELS,
                "upload_reserve_bytes": uploads.UPLOAD_RESERVE_BYTES,
                "rights_policy": {
                    "version": rights_policy.POLICY_VERSION,
                    "declaration_text": rights_policy.DECLARATION_TEXT,
                    "terms_text": rights_policy.TERMS_TEXT,
                },
            }
        )
