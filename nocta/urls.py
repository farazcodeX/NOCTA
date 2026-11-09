from django.contrib import admin
from django.db import connection
from django.urls import include, path
from drf_spectacular.utils import extend_schema, inline_serializer
from drf_spectacular.views import SpectacularAPIView
from rest_framework import serializers
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.routers import DefaultRouter

from apps.catalog.discovery import ArtistDiscovery, Discovery, PlaylistDiscovery
from apps.catalog.media import Avatar, ImageView, PlaylistArtwork
from apps.catalog.views import PlaylistViewSet, TrackViewSet
from apps.moderation.views import ReportViewSet

from . import schema  # noqa: F401


@extend_schema(
    responses=inline_serializer(
        name="Health",
        fields={"service": serializers.CharField(), "status": serializers.CharField()},
    )
)
@api_view(["GET"])
@permission_classes([AllowAny])
def health(request):
    with connection.cursor() as cursor:
        cursor.execute("SELECT 1")
    return Response({"service": "NOCTA", "status": "ok"})


urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/v1/health/", health),
    path("api/v1/schema/", SpectacularAPIView.as_view(), name="schema"),
]

urlpatterns += [path("api/v1/", include("apps.accounts.urls"))]


router = DefaultRouter()
router.register("tracks", TrackViewSet, basename="track")
router.register("playlists", PlaylistViewSet, basename="playlist")
urlpatterns += [path("api/v1/", include(router.urls))]
urlpatterns += [path("api/v1/", include("apps.audio.urls"))]

urlpatterns += [
    path("api/v1/", include("apps.social.urls")),
    path("api/v1/discovery/", Discovery.as_view()),
]

moderation_router = DefaultRouter()
moderation_router.register("reports", ReportViewSet, basename="report")
urlpatterns += [path("api/v1/", include(moderation_router.urls))]

urlpatterns += [
    path("api/v1/tracks/<uuid:pk>/artwork/", ImageView.as_view()),
    path("api/v1/playlists/<uuid:pk>/artwork/", PlaylistArtwork.as_view()),
    path("api/v1/users/<str:username>/avatar/", Avatar.as_view()),
]

urlpatterns += [
    path("api/v1/discovery/artists/", ArtistDiscovery.as_view()),
    path("api/v1/discovery/playlists/", PlaylistDiscovery.as_view()),
]
