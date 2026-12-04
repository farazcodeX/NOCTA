from django.db import models
from django.utils import timezone

from nocta.api import Entity


class AudioAsset(Entity):
    track = models.OneToOneField("catalog.Track", on_delete=models.CASCADE, related_name="audio")
    original_key = models.CharField(max_length=200)
    playback_key = models.CharField(max_length=200, blank=True)
    original_bytes = models.PositiveBigIntegerField()
    reserved_bytes = models.PositiveBigIntegerField()
    duration = models.FloatField(null=True)
    codec = models.CharField(max_length=40, blank=True)
    sample_rate = models.PositiveIntegerField(null=True)
    active_version = models.ForeignKey(
        "MediaVersion",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="active_assets",
    )
    waveform = models.JSONField(default=list)
    state = models.CharField(
        max_length=12,
        default="queued",
        choices=[(s, s) for s in ["queued", "processing", "ready", "failed"]],
    )


class ProcessingJob(Entity):
    asset = models.OneToOneField(
        AudioAsset, on_delete=models.CASCADE, related_name="job", null=True, blank=True
    )
    version = models.OneToOneField(
        "MediaVersion", on_delete=models.CASCADE, null=True, blank=True, related_name="job"
    )
    available_at = models.DateTimeField(default=timezone.now)
    state = models.CharField(max_length=12, default="queued", db_index=True)
    attempts = models.PositiveIntegerField(default=0)
    lease_until = models.DateTimeField(null=True)
    lease_token = models.UUIDField(null=True)
    error = models.CharField(max_length=80, blank=True)


class StorageGarbage(Entity):
    key = models.CharField(max_length=200, unique=True)


class MediaVersion(Entity):
    track = models.ForeignKey(
        "catalog.Track", on_delete=models.CASCADE, related_name="media_versions"
    )
    original_key = models.CharField(max_length=200)
    playback_key = models.CharField(max_length=200, blank=True)
    original_bytes = models.PositiveBigIntegerField()
    reserved_bytes = models.PositiveBigIntegerField()
    sha256 = models.CharField(max_length=64, blank=True)
    playback_sha256 = models.CharField(max_length=64, blank=True)
    duration = models.FloatField(null=True)
    codec = models.CharField(max_length=40, blank=True)
    container = models.CharField(max_length=80, blank=True)
    sample_rate = models.PositiveIntegerField(null=True)
    channels = models.PositiveSmallIntegerField(null=True)
    bitrate = models.PositiveIntegerField(null=True)
    playback_bytes = models.PositiveBigIntegerField(default=0)
    playback_bitrate = models.PositiveIntegerField(null=True)
    profile = models.CharField(max_length=80, blank=True)
    playback_metadata = models.JSONField(default=dict)
    bit_depth = models.PositiveSmallIntegerField(null=True)
    waveform = models.JSONField(default=list)
    state = models.CharField(max_length=12, default="queued")

    class Meta:
        indexes = [
            models.Index(fields=["track", "-created_at"], name="media_version_track_created")
        ]


class UploadSession(Entity):
    user = models.ForeignKey(
        "accounts.User", on_delete=models.CASCADE, related_name="audio_uploads"
    )
    track = models.ForeignKey("catalog.Track", on_delete=models.CASCADE, related_name="uploads")
    version = models.OneToOneField(MediaVersion, on_delete=models.SET_NULL, null=True, blank=True)
    idempotency_key = models.CharField(max_length=100)
    expected_bytes = models.PositiveBigIntegerField()
    expected_sha256 = models.CharField(max_length=64, blank=True)
    sha256 = models.CharField(max_length=64, blank=True)
    staging_key = models.CharField(max_length=200, blank=True)
    reserved_bytes = models.PositiveBigIntegerField()
    state = models.CharField(max_length=12, default="initialized")
    expires_at = models.DateTimeField()
    error = models.CharField(max_length=80, blank=True)
    retries = models.PositiveSmallIntegerField(default=0)

    @property
    def original_storage_key(self):
        return f"originals/{self.pk}"

    def abandoned_storage_keys(self):
        keys = {self.staging_key} - {""}
        # Promotion precedes the database commit. A rolled-back completion can
        # leave the source at its original key while the session is still uploaded.
        if self.state == "uploaded" and self.version_id is None:
            keys.add(self.original_storage_key)
        return keys

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["user", "idempotency_key"], name="upload_user_idempotency"
            ),
            models.UniqueConstraint(
                fields=["track"],
                condition=models.Q(
                    state__in=["initialized", "receiving", "uploaded", "queued", "processing"]
                ),
                name="one_pending_track_upload",
            ),
            models.CheckConstraint(
                condition=models.Q(expected_bytes__gt=0), name="upload_positive_size"
            ),
        ]
        indexes = [models.Index(fields=["state", "expires_at"], name="upload_expiry_state")]
