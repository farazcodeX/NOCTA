import re
from collections.abc import Mapping

from django.conf import settings
from django.db import transaction
from django.contrib.auth import get_user_model
from rest_framework.exceptions import AuthenticationFailed
from rest_framework_simplejwt.utils import get_md5_hash_password
from apps.accounts.sessions import valid_session
from apps.catalog.models import Track
from django.core import signing
from django.http import HttpResponse, StreamingHttpResponse
from django.utils.http import http_date
from urllib.parse import quote
from .storage import storage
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

from .authentication import SALT, PlaybackTicketAuthentication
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
        from apps.moderation.policy import require_no_hold

        require_no_hold(track)
        with transaction.atomic():
            get_user_model().objects.select_for_update(no_key=True).get(pk=request.user.pk)
            Track.objects.select_for_update(no_key=True).get(pk=track.pk)
            require_no_hold(track)
            get_object_or_404(AudioAsset, track=track).delete()
        return Response(status=204)


def playable(request, pk):
    track = get_object_or_404(tracks_for(request.user), pk=pk)
    if track.taken_down or not track.owner.is_active:
        raise PermissionDenied("Playback unavailable")
    return get_object_or_404(AudioAsset, track=track, state="ready")


class Stream(generics.GenericAPIView):
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "media"
    serializer_class = AudioSerializer
    permission_classes = [permissions.AllowAny]

    def get(self, request, pk):
        asset = playable(request, pk)
        if not asset.playback_key:
            return Response({"detail": "Playback temporarily unavailable"}, status=503)
        path = media_path(asset.playback_key)
        if not path.is_file():
            return Response({"detail": "Playback temporarily unavailable"}, status=503)
        size = path.stat().st_size
        modified = http_date(path.stat().st_mtime)
        start = 0
        end = size - 1
        status = 200
        etag = '"' + str(asset.active_version_id or asset.pk) + '"'
        header = request.headers.get("Range", "") if request.method == "GET" else ""
        if request.headers.get("If-Range", etag) not in {etag, modified}:
            header = ""
        if header:
            match = re.fullmatch(r"bytes=(\d*)-(\d*)", header)
            try:
                if len(header) > 128 or not match or not any(match.groups()):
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
                response["Cache-Control"] = "private, no-store"
                response["Accept-Ranges"] = "bytes"
                return response
            status = 206

        from apps.discovery.events import delivered

        from apps.discovery.history import mark_history_delivery

        delivered(request, asset)
        mark_history_delivery(request, asset)
        if settings.NOCTA_DELIVERY == "nginx":
            response = HttpResponse(content_type="audio/mpeg")
            prefix = "/_protected_head/" if request.method == "HEAD" else "/_protected/"
            response["X-Accel-Redirect"] = prefix + quote(asset.playback_key)
            response["Cache-Control"] = "private, no-store"
            response["ETag"] = etag
            response["Last-Modified"] = modified
            response["Accept-Ranges"] = "bytes"
            return response

        def chunks():
            with storage().open(asset.playback_key) as f:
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
        response["Last-Modified"] = modified
        response["Cache-Control"] = "private, no-store"
        if status == 206:
            response["Content-Range"] = f"bytes {start}-{end}/{size}"
        return response

    def head(self, request, pk):
        return self.get(request, pk)


class Waveform(generics.GenericAPIView):
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "media"
    serializer_class = AudioSerializer
    permission_classes = [permissions.AllowAny]

    def get(self, request, pk):
        asset = playable(request, pk)
        response = Response({"duration": asset.duration, "peaks": asset.waveform})
        response["Cache-Control"] = "private, no-store"
        return response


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
    503: inline_serializer(name="StreamUnavailable", fields={"detail": serializers.CharField()}),
}
Stream = extend_schema_view(
    get=extend_schema(
        responses=stream_responses,
        parameters=[
            OpenApiParameter("Range", str, OpenApiParameter.HEADER),
            OpenApiParameter("If-Range", str, OpenApiParameter.HEADER),
            OpenApiParameter("playback_session", str, OpenApiParameter.QUERY),
        ],
    ),
    head=extend_schema(
        operation_id="tracks_stream_head",
        description="Return playback metadata without a body. Range headers are ignored.",
        responses={
            200: OpenApiResponse(description="Playback metadata"),
            503: OpenApiResponse(description="Media unavailable"),
        },
        parameters=[
            OpenApiParameter(name, kind, OpenApiParameter.HEADER, response=[200])
            for name, kind in [
                ("Accept-Ranges", str),
                ("Content-Length", int),
                ("ETag", str),
                ("Last-Modified", str),
                ("Cache-Control", str),
            ]
        ],
    ),
)(Stream)
Waveform = extend_schema_view(
    get=extend_schema(
        responses=inline_serializer(
            name="Waveform",
            fields={
                "duration": serializers.FloatField(allow_null=True),
                "peaks": serializers.ListField(child=serializers.FloatField()),
            },
        )
    )
)(Waveform)

Stream.authentication_classes = [PlaybackTicketAuthentication, Authentication]


class PlaybackTicketRequest(serializers.Serializer):
    recently_played = serializers.BooleanField(required=False, default=False)
    ticket = serializers.CharField(required=False, max_length=2048, trim_whitespace=False)


class PlaybackTicket(generics.GenericAPIView):
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "playback_ticket"
    permission_classes = [permissions.IsAuthenticated]
    serializer_class = PlaybackTicketRequest

    def get_throttles(self):
        if isinstance(self.request.data, Mapping) and "ticket" in self.request.data:
            self.throttle_scope = "playback_ticket_renewal"
        return super().get_throttles()

    @extend_schema(
        request=PlaybackTicketRequest,
        responses=inline_serializer(
            name="PlaybackTicket",
            fields={
                "url": serializers.CharField(),
                "expires_in": serializers.IntegerField(),
                "history_session": serializers.UUIDField(required=False),
                "history_threshold": serializers.FloatField(required=False),
            },
        ),
    )
    def post(self, request, pk):
        asset = playable(request, pk)
        if request.auth is None:
            raise AuthenticationFailed("Playback tickets require a JWT session")
        valid_session(request.auth, request.user)
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        claims = {
            "track": str(pk),
            "user": str(request.user.pk),
            "version": request.user.token_version,
            "sid": request.auth.get("sid"),
            "password": get_md5_hash_password(request.user.password),
        }
        prior = serializer.validated_data.get("ticket")
        if prior is not None:
            try:
                # A short grace period is only for proof accompanying a live JWT.
                # PlaybackTicketAuthentication still enforces the normal media TTL.
                previous = signing.loads(prior, salt=SALT, max_age=2 * settings.NOCTA_PLAYBACK_TTL)
            except signing.BadSignature:
                raise serializers.ValidationError({"ticket": "Invalid renewal proof."}) from None
            history_id = previous.pop("history", None)
            if previous != claims:
                raise serializers.ValidationError({"ticket": "Invalid renewal proof."})
            if history_id:
                claims["history"] = history_id
        history = {}
        if prior is None and serializer.validated_data["recently_played"]:
            from apps.discovery.history import start_history

            attempt = start_history(request.user, request.auth, asset)
            if attempt:
                claims["history"] = str(attempt.pk)
                history = {
                    "history_session": attempt.pk,
                    "history_threshold": min(5, attempt.duration / 2),
                }
        token = signing.dumps(claims, salt=SALT)
        response = Response(
            {
                "url": f"/api/v1/tracks/{pk}/stream/?ticket={token}",
                "expires_in": settings.NOCTA_PLAYBACK_TTL,
                **history,
            }
        )
        response["Cache-Control"] = "no-store"
        return response
