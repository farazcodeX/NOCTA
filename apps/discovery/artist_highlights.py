"""Public editorial highlights for an account's owned and credited music."""

from django.db.models import Count, Exists, F, OuterRef, Q
from django.shortcuts import get_object_or_404
from drf_spectacular.utils import extend_schema, extend_schema_field
from rest_framework import serializers
from rest_framework.response import Response

from apps.catalog.models import Track
from apps.catalog.serializers import ArtistIdentitySerializer
from nocta.media_urls import image_url

from . import queries
from .views import PublicBase


class HighlightTrackSerializer(serializers.Serializer):
    id = serializers.UUIDField()
    title = serializers.CharField()
    artwork_url = serializers.SerializerMethodField()
    artist_details = serializers.SerializerMethodField()
    duration = serializers.FloatField(source="audio.duration", allow_null=True)
    published_at = serializers.DateTimeField(allow_null=True)

    def get_artwork_url(self, track) -> str | None:
        return image_url("track", track.pk, track.artwork)

    @extend_schema_field(ArtistIdentitySerializer(many=True))
    def get_artist_details(self, track):
        return ArtistIdentitySerializer(
            [artist for artist in track.artists.all() if artist.is_active and not artist.private],
            many=True,
        ).data


class ArtistHighlightsSerializer(serializers.Serializer):
    latest = HighlightTrackSerializer(allow_null=True)
    tracks = HighlightTrackSerializer(many=True)
    track_order = serializers.ChoiceField(choices=["popular", "recent"])
    related_artists = ArtistIdentitySerializer(many=True)


class ArtistHighlights(PublicBase):
    serializer_class = ArtistHighlightsSerializer

    @extend_schema(responses=ArtistHighlightsSerializer)
    def get(self, request, username):
        artist = get_object_or_404(queries.public_profiles(), username=username)
        public = queries.public_tracks()
        credits = Track.artists.through.objects.filter(user_id=artist.pk)
        music = public.filter(Q(owner=artist) | Exists(credits.filter(track_id=OuterRef("pk"))))
        ranked = list(queries.popularity(music)[:5])
        popular = bool(ranked and ranked[0].score > 0)
        latest = (
            music.filter(published_at__isnull=False)
            .order_by(F("published_at").desc(), "id")
            .first()
        )
        shared_tracks = public.filter(Exists(credits.filter(track_id=OuterRef("pk"))))
        related = (
            queries.public_profiles()
            .exclude(pk=artist.pk)
            .filter(credits__in=shared_tracks.values("pk"))
            .annotate(shared=Count("credits", distinct=True))
            .order_by("-shared", "username", "id")[:6]
        )
        return Response(
            self.get_serializer(
                {
                    "latest": latest,
                    "tracks": [track for track in ranked if not popular or track.score > 0],
                    "track_order": "popular" if popular else "recent",
                    "related_artists": related,
                }
            ).data
        )
