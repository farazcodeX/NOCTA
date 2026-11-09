from datetime import timedelta

from django.contrib.auth import get_user_model
from django.db.models import Count, F, Q
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import generics
from rest_framework.exceptions import ValidationError

from apps.accounts.serializers import ProfileSerializer

from .policy import tracks_for
from .serializers import TrackSerializer
from .views import PlaylistViewSet


class Discovery(generics.ListAPIView):
    serializer_class = TrackSerializer
    search_fields = ["title", "description", "owner__username"]
    ordering_fields = ["created_at", "score"]

    def get_queryset(self):
        mode = self.request.query_params.get("mode", "recent")
        if mode not in {"recent", "popular", "trending", "related"}:
            raise ValidationError("Unknown discovery mode")
        qs = tracks_for(self.request.user).filter(
            visibility="public",
            status="published",
            taken_down=False,
            owner__is_active=True,
            audio__state="ready",
        )
        if mode == "related":
            seed = get_object_or_404(
                tracks_for(self.request.user), pk=self.request.query_params.get("track")
            )
            qs = qs.filter(genre=seed.genre).exclude(pk=seed.pk)
        if self.request.query_params.get("genre"):
            qs = qs.filter(genre=self.request.query_params["genre"])
        if self.request.query_params.get("tag"):
            qs = qs.filter(tags__contains=[self.request.query_params["tag"].lower()])
        if mode in {"popular", "trending"}:
            cutoff = timezone.now() - timedelta(days=7)
            likes = Q(like__created_at__gte=cutoff) if mode == "trending" else Q()
            reposts = Q(repost__created_at__gte=cutoff) if mode == "trending" else Q()
            qs = qs.annotate(
                likes=Count("like", filter=likes, distinct=True),
                reposts=Count("repost", filter=reposts, distinct=True),
            )
            return qs.annotate(score=F("likes") + 2 * F("reposts")).order_by(
                "-score", "-created_at", "id"
            )
        return qs.order_by("-created_at", "id")


class ArtistDiscovery(generics.ListAPIView):
    serializer_class = ProfileSerializer
    search_fields = ["username", "biography"]
    ordering_fields = ["username"]

    def get_queryset(self):
        return (
            get_user_model()
            .objects.filter(
                private=False,
                is_active=True,
                tracks__in=tracks_for(self.request.user).filter(
                    visibility="public", status="published", audio__state="ready", taken_down=False
                ),
            )
            .distinct()
            .order_by("username")
        )


class PlaylistDiscovery(generics.ListAPIView):
    serializer_class = PlaylistViewSet.serializer_class
    search_fields = ["title", "description"]
    ordering_fields = ["created_at", "title"]

    def get_queryset(self):
        return PlaylistViewSet.get_queryset(self).filter(
            visibility="public", taken_down=False, owner__is_active=True
        )
