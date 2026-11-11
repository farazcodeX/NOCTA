from django.db.models import Q, Exists, OuterRef
from apps.discovery.queries import public_tracks, public_playlists
from .models import Activity, Notification, Follow, Like, Repost


def activities():
    return Activity.objects.filter(
        Q(track__in=public_tracks()) | Q(playlist__in=public_playlists()),
        actor__is_active=True,
        actor__private=False,
    ).select_related("actor", "track", "playlist")


def notifications(user):
    return (
        Notification.objects.filter(
            recipient=user, dismissed=False, actor__is_active=True, actor__private=False
        )
        .alias(
            follows=Exists(Follow.objects.filter(follower_id=OuterRef("actor_id"), followee=user)),
            likes=Exists(
                Like.objects.filter(user_id=OuterRef("actor_id"), track_id=OuterRef("track_id"))
            ),
            reposts=Exists(
                Repost.objects.filter(user_id=OuterRef("actor_id"), track_id=OuterRef("track_id"))
            ),
        )
        .filter(
            Q(kind="follow", follows=True)
            | Q(kind="like", likes=True, track__in=public_tracks())
            | Q(kind="repost", reposts=True, track__in=public_tracks())
            | Q(kind="comment", comment__isnull=False, track__in=public_tracks())
        )
        .select_related("actor", "track", "comment")
    )
