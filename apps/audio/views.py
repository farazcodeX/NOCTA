import re

from django.conf import settings
from django.core import signing
from django.http import HttpResponse, StreamingHttpResponse
from django.shortcuts import get_object_or_404
from drf_spectacular.utils import (
    OpenApiParameter,
    OpenApiResponse,
    OpenApiTypes,
    extend_schema,
    extend_schema_view,
    inline_serializer,
)
from rest_framework import generics, permissions, serializers
from rest_framework.exceptions import PermissionDenied
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle

from apps.accounts.authentication import Authentication
from apps.catalog.policy import require_owner, tracks_for

from .authentication import SALT, TTL, PlaybackTicketAuthentication
from .models import AudioAsset
from .services import media_path, upload


class UploadSerializer(serializers.Serializer):
    file = serializers.FileField()


class AudioSerializer(serializers.ModelSerializer):
    class Meta:
        model = AudioAsset
        fields = ["id", "state", "duration", "codec", "sample_rate", "original_bytes"]


class AudioView(generics.GenericAPIView):
    permission_classes = [permissions.IsAuthenticated]
    serializer_class = UploadSerializer
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "upload"

    def post(self, request, pk):
        track = get_object_or_404(tracks_for(request.user), pk=pk)
        require_owner(request.user, track)
        if track.taken_down:
            raise PermissionDenied("Track is under moderation")
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        asset = upload(track, request.user, serializer.validated_data["file"])
        return Response(AudioSerializer(asset).data, status=202)

    def get(self, request, pk):
        track = get_object_or_404(tracks_for(request.user), pk=pk)
        require_owner(request.user, track)
        return Response(AudioSerializer(get_object_or_404(AudioAsset, track=track)).data)

    def delete(self, request, pk):
        track = get_object_or_404(tracks_for(request.user), pk=pk)
        require_owner(request.user, track)
        get_object_or_404(AudioAsset, track=track).delete()
        return Response(status=204)


def playable(request, pk):
    track = get_object_or_404(tracks_for(request.user), pk=pk)
    if track.taken_down or not track.owner.is_active:
        raise PermissionDenied("Playback unavailable")
    return get_object_or_404(AudioAsset, track=track, state="ready")


class Stream(generics.GenericAPIView):
    serializer_class = AudioSerializer
    permission_classes = [permissions.AllowAny]

    def get(self, request, pk):
        asset = playable(request, pk)
        path = media_path(asset.playback_key)
        if not path.is_file():
            return Response({"detail": "Playback temporarily unavailable"}, status=503)
        if settings.NOCTA_DELIVERY == "nginx":
            response = HttpResponse(content_type="audio/mpeg")
            response["X-Accel-Redirect"] = "/_protected/" + asset.playback_key
            response["Cache-Control"] = "private, no-store"
            return response
        size = path.stat().st_size
        start = 0
        end = size - 1
        status = 200
        etag = '"' + str(asset.pk) + '"'
        header = request.headers.get("Range", "") if request.method == "GET" else ""
        if request.headers.get("If-Range", etag) != etag:
            header = ""
        if header:
            match = re.fullmatch(r"bytes=(\d*)-(\d*)", header)
            try:
                if not match or not any(match.groups()):
                    raise ValueError()
                left, right = match.groups()
                if left:
                    start = int(left)
                    end = min(int(right), size - 1) if right else size - 1
                else:
                    if int(right) <= 0:
                        raise ValueError()
                    start = max(0, size - int(right))
                if start > end or start >= size:
                    raise ValueError()
            except ValueError:
                response = HttpResponse(status=416)
                response["Content-Range"] = f"bytes */{size}"
                return response
            status = 206

        def chunks():
            with path.open("rb") as f:
                f.seek(start)
                remaining = end - start + 1
                while remaining:
                    chunk = f.read(min(65536, remaining))
                    if not chunk:
                        break
                    remaining -= len(chunk)
                    yield chunk

        response = StreamingHttpResponse(
            chunks() if request.method != "HEAD" else [], status=status, content_type="audio/mpeg"
        )
        response["Content-Length"] = str(end - start + 1)
        response["Accept-Ranges"] = "bytes"
        response["ETag"] = etag
        response["Cache-Control"] = "private, no-store"
        if status == 206:
            response["Content-Range"] = f"bytes {start}-{end}/{size}"
        return response

    def head(self, request, pk):
        return self.get(request, pk)


class Waveform(generics.GenericAPIView):
    serializer_class = AudioSerializer
    permission_classes = [permissions.AllowAny]

    def get(self, request, pk):
        asset = playable(request, pk)
        return Response({"duration": asset.duration, "peaks": asset.waveform})


AudioView = extend_schema_view(
    post=extend_schema(
        request={"multipart/form-data": UploadSerializer}, responses={202: AudioSerializer}
    ),
    get=extend_schema(responses=AudioSerializer),
    delete=extend_schema(responses={204: None}),
)(AudioView)
stream_responses = {
    (200, "audio/mpeg"): OpenApiResponse(
        OpenApiTypes.BINARY, description="MP3 bytes; production delegates to Nginx"
    ),
    (206, "audio/mpeg"): OpenApiResponse(
        OpenApiTypes.BINARY, description="Requested single byte range"
    ),
    416: OpenApiResponse(description="Unsatisfiable range, Content-Range: bytes */size"),
}
Stream = extend_schema_view(
    get=extend_schema(
        responses=stream_responses,
        parameters=[
            OpenApiParameter("Range", str, OpenApiParameter.HEADER),
            OpenApiParameter("If-Range", str, OpenApiParameter.HEADER),
        ],
    ),
    head=extend_schema(responses=stream_responses),
)(Stream)
Waveform = extend_schema_view(
    get=extend_schema(
        responses=inline_serializer(
            name="Waveform",
            fields={
                "duration": serializers.FloatField(),
                "peaks": serializers.ListField(child=serializers.FloatField()),
            },
        )
    )
)(Waveform)

Stream.authentication_classes = [Authentication, PlaybackTicketAuthentication]


class PlaybackTicket(generics.GenericAPIView):
    permission_classes = [permissions.IsAuthenticated]
    serializer_class = UploadSerializer

    @extend_schema(
        request=None,
        responses=inline_serializer(
            name="PlaybackTicket",
            fields={"url": serializers.CharField(), "expires_in": serializers.IntegerField()},
        ),
    )
    def post(self, request, pk):
        playable(request, pk)
        token = signing.dumps(
            {"track": str(pk), "user": str(request.user.pk), "version": request.user.token_version},
            salt=SALT,
        )
        response = Response(
            {"url": f"/api/v1/tracks/{pk}/stream/?ticket={token}", "expires_in": TTL}
        )
        response["Cache-Control"] = "no-store"
        return response
