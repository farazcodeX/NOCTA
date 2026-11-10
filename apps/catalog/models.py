from django.conf import settings
from django.db import models

from nocta.api import Entity


class Track(Entity):
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="tracks"
    )
    title = models.CharField(max_length=200)
    description = models.TextField(blank=True, max_length=10000)
    genre = models.CharField(max_length=80, blank=True, db_index=True)
    tags = models.JSONField(default=list)
    artists = models.ManyToManyField(settings.AUTH_USER_MODEL, related_name="credits", blank=True)
    artwork = models.ImageField(upload_to="artwork/", blank=True)
    visibility = models.CharField(
        max_length=7, choices=[("public", "public"), ("private", "private")], default="private"
    )
    status = models.CharField(
        max_length=9, choices=[("draft", "draft"), ("published", "published")], default="draft"
    )
    taken_down = models.BooleanField(default=False)
    deleted = models.BooleanField(default=False)
    published_at = models.DateTimeField(null=True, blank=True, editable=False)

    class Meta:
        indexes = [
            models.Index(fields=["visibility", "status", "-created_at"]),
            models.Index(fields=["owner", "-created_at", "id"], name="track_owner_created_id"),
        ]
        constraints = [
            models.CheckConstraint(condition=~models.Q(title=""), name="track_title_nonempty"),
            models.CheckConstraint(
                condition=models.Q(visibility__in=["public", "private"]),
                name="track_visibility_valid",
            ),
            models.CheckConstraint(
                condition=models.Q(status__in=["draft", "published"]), name="track_status_valid"
            ),
        ]


class Playlist(Entity):
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="playlists"
    )
    title = models.CharField(max_length=200)
    description = models.TextField(blank=True, max_length=10000)
    artwork = models.ImageField(upload_to="playlist-artwork/", blank=True)
    visibility = models.CharField(
        max_length=7, choices=[("public", "public"), ("private", "private")], default="private"
    )
    collaborators = models.ManyToManyField(
        settings.AUTH_USER_MODEL, related_name="collaborations", blank=True
    )
    published_at = models.DateTimeField(null=True, blank=True, editable=False)
    revision = models.PositiveIntegerField(default=0)
    taken_down = models.BooleanField(default=False)
    deleted = models.BooleanField(default=False)

    class Meta:
        indexes = [
            models.Index(fields=["owner", "-created_at", "id"], name="playlist_owner_created_id")
        ]
        constraints = [
            models.CheckConstraint(condition=~models.Q(title=""), name="playlist_title_nonempty"),
            models.CheckConstraint(
                condition=models.Q(visibility__in=["public", "private"]),
                name="playlist_visibility_valid",
            ),
        ]


class PlaylistItem(Entity):
    playlist = models.ForeignKey(Playlist, on_delete=models.CASCADE, related_name="items")
    track = models.ForeignKey(Track, on_delete=models.CASCADE)
    position = models.PositiveIntegerField()

    class Meta:
        ordering = ["position"]
        constraints = [
            models.UniqueConstraint(fields=["playlist", "track"], name="playlist_track_unique"),
            models.UniqueConstraint(
                fields=["playlist", "position"], name="playlist_position_unique"
            ),
        ]
