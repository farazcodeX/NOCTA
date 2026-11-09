from django.db import models

from nocta.api import Entity


class AudioAsset(Entity):
    track = models.OneToOneField("catalog.Track", on_delete=models.CASCADE, related_name="audio")
    original_key = models.CharField(max_length=200)
    playback_key = models.CharField(max_length=200, blank=True)
    original_bytes = models.PositiveBigIntegerField()
    reserved_bytes = models.PositiveBigIntegerField()
    duration = models.FloatField()
    codec = models.CharField(max_length=40)
    sample_rate = models.PositiveIntegerField()
    waveform = models.JSONField(default=list)
    state = models.CharField(
        max_length=12,
        default="queued",
        choices=[(s, s) for s in ["queued", "processing", "ready", "failed"]],
    )


class ProcessingJob(Entity):
    asset = models.OneToOneField(AudioAsset, on_delete=models.CASCADE, related_name="job")
    state = models.CharField(max_length=12, default="queued", db_index=True)
    attempts = models.PositiveIntegerField(default=0)
    lease_until = models.DateTimeField(null=True)
    lease_token = models.UUIDField(null=True)
    error = models.CharField(max_length=80, blank=True)


class StorageGarbage(Entity):
    key = models.CharField(max_length=200, unique=True)
