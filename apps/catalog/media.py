import mimetypes
from urllib.parse import quote

from django.conf import settings
from django.contrib.auth import get_user_model
from django.http import FileResponse, HttpResponse
from django.shortcuts import get_object_or_404
from drf_spectacular.utils import OpenApiTypes, extend_schema, extend_schema_view
from rest_framework import generics, permissions
from rest_framework.exceptions import NotFound

from apps.audio.services import media_path
from apps.audio.views import AudioSerializer

from .policy import playlists_for, tracks_for
from apps.moderation.policy import restricted_accounts


class ImageView(generics.GenericAPIView):
    permission_classes = [permissions.AllowAny]
    serializer_class = AudioSerializer
    kind = "track"

    def get(self, request, pk=None, username=None):
        if self.kind == "user":
            qs = (
                get_user_model()
                .objects.filter(is_active=True)
                .exclude(pk__in=restricted_accounts())
            )
            if not request.user.is_authenticated or request.user.username != username:
                qs = qs.filter(private=False)
            field = get_object_or_404(qs, username=username).avatar
        else:
            qs = tracks_for(request.user) if self.kind == "track" else playlists_for(request.user)
            obj = get_object_or_404(qs, pk=pk)
            if obj.taken_down:
                raise NotFound()
            field = obj.artwork
        if not field:
            raise NotFound()
        path = media_path(field.name)
        if not path.is_file():
            raise NotFound()
        content_type = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
        if settings.NOCTA_DELIVERY == "nginx":
            response = HttpResponse(content_type=content_type)
            response["X-Accel-Redirect"] = "/_protected/" + quote(field.name)
        else:
            response = FileResponse(path.open("rb"), content_type=content_type)
        response["Cache-Control"] = "private, no-store"
        return response


class PlaylistArtwork(ImageView):
    kind = "playlist"


class Avatar(ImageView):
    kind = "user"


for cls in [ImageView, PlaylistArtwork, Avatar]:
    extend_schema_view(
        get=extend_schema(
            responses={
                (200, "image/*"): OpenApiTypes.BINARY,
                (200, "application/octet-stream"): OpenApiTypes.BINARY,
            }
        )
    )(cls)
