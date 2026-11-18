import django_filters
from django.contrib.auth import get_user_model
from django.db.models import Q

from .models import Playlist, Track


class TrackFilter(django_filters.FilterSet):
    audio_state = django_filters.ChoiceFilter(
        field_name="audio__state",
        choices=[(state, state) for state in ["queued", "processing", "ready", "failed"]],
    )
    genre = django_filters.CharFilter(method="filter_genre")
    owner = django_filters.UUIDFilter(field_name="owner_id")
    artists = django_filters.UUIDFilter(method="filter_artists")
    status = django_filters.ChoiceFilter(choices=Track._meta.get_field("status").choices)
    visibility = django_filters.ChoiceFilter(choices=Track._meta.get_field("visibility").choices)

    def filter_artists(self, qs, name, value):
        allowed = Q(private=False)
        if self.request and self.request.user.is_authenticated:
            allowed |= Q(pk=self.request.user.pk)
        if not get_user_model().objects.filter(allowed, pk=value, is_active=True).exists():
            return qs.none()
        return qs.filter(artists__id=value).distinct()

    def filter_genre(self, qs, name, value):
        return qs.filter(genre__iexact=value.strip().casefold())

    class Meta:
        model = Track
        fields = ["genre", "owner", "artists", "status", "visibility"]


class PlaylistFilter(django_filters.FilterSet):
    owner = django_filters.UUIDFilter(field_name="owner_id")
    visibility = django_filters.ChoiceFilter(choices=Playlist._meta.get_field("visibility").choices)

    class Meta:
        model = Playlist
        fields = ["owner", "visibility"]
