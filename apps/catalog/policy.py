from django.contrib.auth import get_user_model
from django.db.models import BooleanField, Exists, OuterRef, Prefetch, Q, Value
from rest_framework.exceptions import PermissionDenied

from .models import Playlist, Track
from apps.moderation.policy import visible, restricted_accounts


def unrestricted_artists():
    return get_user_model().objects.exclude(pk__in=restricted_accounts())


def artist_prefetch():
    return Prefetch("artists", queryset=unrestricted_artists())


def tracks_for(user):
    public = Q(
        visibility="public",
        status="published",
        taken_down=False,
        owner__is_active=True,
        audio__state="ready",
    )
    if user.is_authenticated:
        public |= Q(owner=user)
    return (
        visible(Track.objects.filter(public, deleted=False), "track")
        .select_related("owner", "audio")
        .prefetch_related(artist_prefetch())
    )


def playlists_for(user):
    public = Q(visibility="public", taken_down=False, owner__is_active=True)
    if user.is_authenticated:
        public |= Q(owner=user) | Q(collaborators=user, taken_down=False, owner__is_active=True)
    return (
        visible(Playlist.objects.filter(public, deleted=False), "playlist")
        .annotate(
            viewer_is_editor=(
                Exists(
                    Playlist.collaborators.through.objects.filter(
                        playlist_id=OuterRef("pk"), user_id=user.pk
                    )
                )
                if user.is_authenticated
                else Value(False, output_field=BooleanField())
            )
        )
        .distinct()
        .select_related("owner")
    )


def require_owner(user, obj):
    if obj.owner_id != user.pk:
        raise PermissionDenied("Only the owner may perform this action")


def require_editor(user, playlist):
    if playlist.owner_id != user.pk and not playlist.collaborators.filter(pk=user.pk).exists():
        raise PermissionDenied("Playlist edit permission required")
