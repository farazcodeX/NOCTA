from django.conf import settings
from django.db import models
from nocta.api import Entity


class PlaybackSession(Entity):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    auth_session = models.ForeignKey("accounts.AuthSession", on_delete=models.CASCADE)
    track = models.ForeignKey("catalog.Track", on_delete=models.CASCADE)
    version = models.ForeignKey("audio.MediaVersion", null=True, on_delete=models.SET_NULL)
    duration = models.FloatField()
    delivered_at = models.DateTimeField(null=True)
    expires_at = models.DateTimeField(db_index=True)
    completed = models.BooleanField(default=False)
    for_history = models.BooleanField(default=False)

    class Meta:
        indexes = [models.Index(fields=["user", "created_at"], name="playback_user_created")]


class PlayCredit(Entity):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL)
    track = models.ForeignKey("catalog.Track", on_delete=models.CASCADE)
    day = models.DateField(db_index=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["user", "track", "day"], name="one_listener_track_day")
        ]


class TrackDailyStats(models.Model):
    track = models.ForeignKey("catalog.Track", on_delete=models.CASCADE, related_name="daily_stats")
    day = models.DateField(db_index=True)
    plays = models.PositiveIntegerField(default=0)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["track", "day"], name="one_track_daily_stat")
        ]


class RecentlyPlayed(Entity):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    track = models.ForeignKey("catalog.Track", on_delete=models.CASCADE)
    last_played_at = models.DateTimeField()

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["user", "track"], name="recently_played_user_track")
        ]
        indexes = [
            models.Index(
                fields=["user", "-last_played_at", "track"], name="recently_played_recency"
            )
        ]
