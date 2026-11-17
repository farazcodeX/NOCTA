from django.db.models import Q, Exists, OuterRef, F
from apps.moderation.policy import content_ids, restricted_accounts
from apps.discovery.queries import public_tracks, public_playlists
from .models import Activity, Notification, Follow, Like, Repost


def activities():
    return (
        Activity.objects.filter(
            Q(track__in=public_tracks()) | Q(playlist__in=public_playlists()),
            actor__is_active=True,
            actor__private=False,
        )
        .exclude(actor_id__in=restricted_accounts())
        .exclude(comment_id__in=content_ids("comment"))
        .exclude(
            Q(
                kind="repost",
                track__repost__pk__in=content_ids("repost"),
                track__repost__user_id=F("actor_id"),
            )
        )
        .select_related("actor", "track", "playlist")
    )


def notifications(user):
    return (
        Notification.objects.filter(
            recipient=user, dismissed=False, actor__is_active=True, actor__private=False
        )
        .exclude(actor_id__in=restricted_accounts())
        .exclude(comment_id__in=content_ids("comment"))
        .alias(
            follows=Exists(Follow.objects.filter(follower_id=OuterRef("actor_id"), followee=user)),
            subscribed=Exists(
                Follow.objects.filter(follower=user, followee_id=OuterRef("actor_id"))
            ),
            likes=Exists(
                Like.objects.filter(user_id=OuterRef("actor_id"), track_id=OuterRef("track_id"))
            ),
            reposts=Exists(
                Repost.objects.exclude(pk__in=content_ids("repost")).filter(
                    user_id=OuterRef("actor_id"), track_id=OuterRef("track_id")
                )
            ),
        )
        .filter(
            Q(kind="follow", follows=True)
            | Q(kind="like", likes=True, track__in=public_tracks())
            | Q(kind="repost", reposts=True, track__in=public_tracks())
            | Q(kind="comment", comment__isnull=False, track__in=public_tracks())
            | Q(kind="publish_track", subscribed=True, track__in=public_tracks())
            | Q(kind="publish_playlist", subscribed=True, playlist__in=public_playlists())
        )
        .select_related("actor", "track", "comment", "playlist")
    )
