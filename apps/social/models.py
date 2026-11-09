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

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=models.Q(timestamp__isnull=True) | models.Q(timestamp__gte=0),
                name="comment_timestamp_nonnegative",
            )
        ]


class Activity(Entity):
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    track = models.ForeignKey("catalog.Track", on_delete=models.CASCADE)
    kind = models.CharField(max_length=20)

    class Meta:
        indexes = [models.Index(fields=["actor", "-created_at"])]
