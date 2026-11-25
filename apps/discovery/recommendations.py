"""Rank eligible public tracks using explicit first-party relationships."""

from drf_spectacular.utils import extend_schema_field
from django.db.models import Case, Exists, F, OuterRef, Q, Subquery, Value, When
from rest_framework import generics, permissions, serializers

from apps.catalog.models import Track
from apps.catalog.serializers import ArtistIdentitySerializer
from apps.social.models import Follow, Like
from nocta.api import Pagination
from nocta.media_urls import image_url

from . import queries
from .views import PublicBase


def recommendations(user):
    public = queries.public_tracks()
    follows = Follow.objects.filter(follower=user)
    followed_credit = queries.public_profiles().filter(
        pk__in=follows.values("followee_id"), credits=OuterRef("pk")
    )
    likes = Like.objects.filter(user=user)
    seeds = (
        likes.filter(track_id__in=public.values("pk"))
        .order_by("-created_at", "-id")
        .values("track_id")[:50]
    )
    liked_creators = Track.objects.filter(pk__in=Subquery(seeds)).values("owner_id")
    return (
        public.exclude(owner=user)
        .exclude(Exists(likes.filter(track_id=OuterRef("pk"))))
        .annotate(
            reason=Case(
                When(
                    Exists(follows.filter(followee_id=OuterRef("owner_id")))
                    | Exists(followed_credit),
                    then=Value("followed_artist"),
                ),
                When(Q(owner_id__in=liked_creators), then=Value("liked_creator")),
            )
        )
        .filter(reason__isnull=False)
        .order_by("reason", F("published_at").desc(nulls_last=True), "id")
    )


class RecommendationSerializer(serializers.Serializer):
    id = serializers.UUIDField()
    title = serializers.CharField()
    artwork_url = serializers.SerializerMethodField()
    artist_details = serializers.SerializerMethodField()
    recommendation_reason = serializers.ChoiceField(
        source="reason", choices=["followed_artist", "liked_creator"]
    )

    def get_artwork_url(self, obj) -> str | None:
        return image_url("track", obj.pk, obj.artwork)

    @extend_schema_field(ArtistIdentitySerializer(many=True))
    def get_artist_details(self, obj) -> list[dict]:
        return ArtistIdentitySerializer(
            [artist for artist in obj.artists.all() if artist.is_active and not artist.private],
            many=True,
        ).data


class RecommendationPagination(Pagination):
    page_size = 8
    max_page_size = 12


class Recommendations(PublicBase, generics.ListAPIView):
    permission_classes = [permissions.IsAuthenticated]
    serializer_class = RecommendationSerializer
    pagination_class = RecommendationPagination

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return Track.objects.none()
        return recommendations(self.request.user)
