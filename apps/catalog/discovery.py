"""Compatibility discovery routes; indexed services own matching and public policy."""

from django.db.models import Exists, OuterRef, Q, F, Prefetch
from drf_spectacular.utils import OpenApiParameter, OpenApiTypes, extend_schema, extend_schema_view
from rest_framework import generics
from rest_framework.exceptions import ValidationError
from rest_framework.throttling import ScopedRateThrottle
from apps.accounts.serializers import ProfileSerializer
from apps.discovery import queries
from apps.discovery.views import Browse
from .models import PlaylistItem
from .serializers import PlaylistSerializer

Discovery = Browse


@extend_schema_view(
    get=extend_schema(parameters=[OpenApiParameter("search", str, description="Artist search")])
)
class ArtistDiscovery(generics.ListAPIView):
    serializer_class = ProfileSerializer
    filter_backends = []
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "discovery"

    def get_queryset(self):
        text = queries.query_text(self.request.query_params.get("search", ""))
        qs = (
            queries.search(text, "artist")
            if text
            else queries.public_profiles().filter(
                Exists(
                    queries.public_tracks().filter(
                        Q(owner_id=OuterRef("pk")) | Q(artists=OuterRef("pk"))
                    )
                )
            )
        )
        return qs.order_by("username", "id")


PLAYLIST_DISCOVERY_ORDERINGS = ("recent", "oldest", "title", "-title", "-created_at", "created_at")


@extend_schema_view(
    get=extend_schema(
        parameters=[
            OpenApiParameter("search", str, description="Playlist search"),
            OpenApiParameter("creator", OpenApiTypes.UUID),
            OpenApiParameter("genre", str, description="Genre of a public track in the playlist"),
            OpenApiParameter("ordering", str, enum=list(PLAYLIST_DISCOVERY_ORDERINGS)),
        ]
    )
)
class PlaylistDiscovery(generics.ListAPIView):
    serializer_class = PlaylistSerializer
    filter_backends = []
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "discovery"

    def get_queryset(self):
        text = queries.query_text(self.request.query_params.get("search", ""))
        qs = queries.search(text, "playlist") if text else queries.public_playlists()
        creator = self.request.query_params.get("creator")
        if creator:
            from rest_framework import serializers

            qs = qs.filter(owner_id=serializers.UUIDField().run_validation(creator))
        genre = self.request.query_params.get("genre")
        if genre:
            qs = qs.filter(
                Exists(
                    queries.public_tracks().filter(
                        playlistitem__playlist=OuterRef("pk"), genre=queries.normalize(genre)
                    )
                )
            )
        order = self.request.query_params.get("ordering", "recent")
        if order not in PLAYLIST_DISCOVERY_ORDERINGS:
            raise ValidationError("Unsupported playlist ordering")
        expression = (
            F("published_at").asc(nulls_last=True)
            if order in {"oldest", "created_at"}
            else F("published_at").desc(nulls_last=True)
        )
        return qs.order_by(
            order if order in {"title", "-title"} else expression, "id"
        ).prefetch_related(
            Prefetch(
                "items",
                queryset=PlaylistItem.objects.filter(track__in=queries.public_tracks()),
                to_attr="visible_items",
            )
        )
