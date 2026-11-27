from django.conf import settings
from django.db import models

from nocta.api import Entity


class Interaction(Entity):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    track = models.ForeignKey("catalog.Track", on_delete=models.CASCADE)

    class Meta:
        abstract = True


class Like(Interaction):
    class Meta:
        constraints = [models.UniqueConstraint(fields=["user", "track"], name="unique_like")]


class Repost(Interaction):
    class Meta:
        constraints = [models.UniqueConstraint(fields=["user", "track"], name="unique_repost")]


class Follow(Entity):
    follower = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="following"
    )
    followee = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="followers"
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["follower", "followee"], name="unique_follow"),
            models.CheckConstraint(
                condition=~models.Q(follower=models.F("followee")), name="no_self_follow"
            ),
        ]


class Comment(Interaction):
    body = models.TextField(max_length=2000)
    timestamp = models.FloatField(null=True, blank=True)
    offset_ms = models.PositiveBigIntegerField(null=True, blank=True)
    idempotency_key = models.CharField(max_length=100, null=True, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["user", "idempotency_key"], name="comment_actor_idempotency"
            ),
            models.CheckConstraint(
                condition=models.Q(timestamp__isnull=True) | models.Q(timestamp__gte=0),
                name="comment_timestamp_nonnegative",
            ),
        ]


class Activity(Entity):
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    track = models.ForeignKey("catalog.Track", on_delete=models.CASCADE, null=True)
    playlist = models.ForeignKey("catalog.Playlist", on_delete=models.CASCADE, null=True)
    comment = models.ForeignKey(Comment, on_delete=models.CASCADE, null=True)
    source_key = models.CharField(max_length=150, unique=True, null=True)
    kind = models.CharField(max_length=20)

    class Meta:
        indexes = [
            models.Index(fields=["actor", "-created_at"]),
            models.Index(fields=["actor", "-created_at", "-id"], name="social_actor_feed"),
        ]
        constraints = [
            models.CheckConstraint(
                condition=(
                    models.Q(track__isnull=False, playlist__isnull=True)
                    | models.Q(track__isnull=True, playlist__isnull=False)
                ),
                name="activity_one_target",
            )
        ]


class Notification(Entity):
    recipient = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="notifications"
    )
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="sent_notifications"
    )
    kind = models.CharField(
        max_length=20,
        choices=[
            (k, k)
            for k in ["follow", "like", "repost", "comment", "publish_track", "publish_playlist"]
        ],
    )
    track = models.ForeignKey("catalog.Track", on_delete=models.CASCADE, null=True)
    comment = models.ForeignKey(Comment, on_delete=models.CASCADE, null=True)
    playlist = models.ForeignKey("catalog.Playlist", on_delete=models.CASCADE, null=True)
    event_key = models.CharField(max_length=200, unique=True)
    read_at = models.DateTimeField(null=True)
    dismissed = models.BooleanField(default=False)

    class Meta:
        indexes = [
            models.Index(
                fields=["recipient", "-created_at", "-id"], name="notification_recipient_time"
            ),
            models.Index(
                fields=["recipient", "read_at", "-created_at"], name="notification_unread"
            ),
        ]
        constraints = [
            models.CheckConstraint(
                condition=~models.Q(recipient=models.F("actor")), name="notification_not_self"
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(
                        kind="follow",
                        track__isnull=True,
                        comment__isnull=True,
                        playlist__isnull=True,
                    )
                    | models.Q(
                        kind__in=["like", "repost", "publish_track"],
                        track__isnull=False,
                        comment__isnull=True,
                        playlist__isnull=True,
                    )
                    | models.Q(
                        kind="comment",
                        track__isnull=False,
                        comment__isnull=False,
                        playlist__isnull=True,
                    )
                    | models.Q(
                        kind="publish_playlist",
                        track__isnull=True,
                        comment__isnull=True,
                        playlist__isnull=False,
                    )
                ),
                name="notification_target_kind",
            ),
        ]


class NotificationPreference(models.Model):
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, primary_key=True
    )
    social = models.BooleanField(default=True)
    music = models.BooleanField(default=True)
