from django.db.models import Q
from rest_framework.exceptions import PermissionDenied

from .models import Playlist, Track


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
        Track.objects.filter(public, deleted=False)
        .select_related("owner", "audio")
        .prefetch_related("artists")
    )


def playlists_for(user):
    public = Q(visibility="public", taken_down=False, owner__is_active=True)
    if user.is_authenticated:
        public |= Q(owner=user) | Q(collaborators=user, taken_down=False, owner__is_active=True)
    return Playlist.objects.filter(public, deleted=False).distinct().select_related("owner")


def require_owner(user, obj):
    if obj.owner_id != user.pk:
        raise PermissionDenied("Only the owner may perform this action")


def require_editor(user, playlist):
    if playlist.owner_id != user.pk and not playlist.collaborators.filter(pk=user.pk).exists():
        raise PermissionDenied("Playlist edit permission required")
