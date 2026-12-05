"""Upload coordination; byte copies are bounded, decoder work is worker-only."""

import uuid
from datetime import timedelta

from django.conf import settings
from django.contrib.auth import get_user_model
from django.db import transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework.exceptions import APIException, PermissionDenied, ValidationError

from apps.catalog.models import Track
from .models import AudioAsset, MediaVersion, ProcessingJob, StorageGarbage, UploadSession
from .storage import storage

MAX_EXPLICIT_RETRIES = 3
UPLOAD_RESERVE_BYTES = 1048576

PENDING = ["initialized", "receiving", "uploaded", "queued", "processing"]


class UploadConflict(APIException):
    status_code = 409
    default_detail = "Upload state conflicts with this request"


def locked_owner(user, track_id):
    owner = get_object_or_404(get_user_model().objects.select_for_update(no_key=True), pk=user.pk)
    track = get_object_or_404(
        Track.objects.select_for_update(no_key=True), pk=track_id, deleted=False
    )
    if track.owner_id != owner.pk or not owner.is_active or not owner.verified or track.taken_down:
        raise PermissionDenied("Upload is not permitted")
    from apps.moderation.policy import require_capability, require_content

    require_capability(owner, "upload")
    require_content(track, "hide")
    return owner, track


@transaction.atomic
def initiate(user, track_id, size, checksum="", key=None, replace=False):
    owner, track = locked_owner(user, track_id)
    key = key or uuid.uuid4().hex
    previous = UploadSession.objects.filter(user=owner, idempotency_key=key).first()
    if previous:
        if (
            previous.track_id != track.pk
            or previous.expected_bytes != size
            or previous.expected_sha256 != checksum
        ):
            raise UploadConflict("Idempotency key has a different payload")
        return previous
    if not 0 < size <= settings.MAX_AUDIO_BYTES:
        raise ValidationError("Invalid declared upload size")
    if UploadSession.objects.filter(track=track, state__in=PENDING).exists():
        raise UploadConflict("A track upload is already pending")
    if ProcessingJob.objects.filter(
        version__track=track, state__in=["queued", "processing"]
    ).exists():
        raise UploadConflict("A track job is already pending")
    if AudioAsset.objects.filter(track=track).exists() and not replace:
        raise ValidationError("Use replace=true to preserve and replace existing media")
    if (
        UploadSession.objects.filter(user=owner, state__in=PENDING).count()
        >= settings.NOCTA_MAX_UPLOADS
    ):
        raise ValidationError("Concurrent upload limit reached")
    if (
        ProcessingJob.objects.filter(
            version__track__owner=owner, state__in=["queued", "processing"]
        ).count()
        >= settings.NOCTA_MAX_PENDING_JOBS
    ):
        raise ValidationError("Pending processing limit reached")
    reserve = size + UPLOAD_RESERVE_BYTES
    if owner.used_bytes + reserve > owner.quota_bytes:
        raise ValidationError("Storage quota exceeded")
    session = UploadSession.objects.create(
        user=owner,
        track=track,
        expected_bytes=size,
        expected_sha256=checksum,
        idempotency_key=key,
        reserved_bytes=reserve,
        expires_at=timezone.now() + timedelta(seconds=settings.NOCTA_UPLOAD_TTL),
    )
    owner.used_bytes += reserve
    owner.save(update_fields=["used_bytes"])
    return session


def signature_valid(head):
    return (
        head.startswith((b"ID3", b"fLaC", b"OggS"))
        or (head[:4] == b"RIFF" and head[8:12] == b"WAVE")
        or head[4:8] == b"ftyp"
        or (len(head) >= 2 and head[0] == 255 and head[1] & 0xE0 == 0xE0)
    )


def receive(user, pk, uploaded):
    session = get_object_or_404(UploadSession, pk=pk, user=user)
    with transaction.atomic():
        owner, _ = locked_owner(user, session.track_id)
        session = UploadSession.objects.select_for_update().get(pk=pk)
        if session.state != "initialized" or session.expires_at <= timezone.now():
            raise UploadConflict()
        session.state = "receiving"
        session.staging_key = "staging/" + str(session.pk)
        session.save(update_fields=["state", "staging_key", "updated_at"])
    store = storage()
    try:
        count, digest, head = store.write(
            session.staging_key,
            uploaded.chunks(),
            min(session.expected_bytes, settings.MAX_AUDIO_BYTES),
        )
        if (
            count != session.expected_bytes
            or not signature_valid(head)
            or (session.expected_sha256 and digest != session.expected_sha256)
        ):
            raise ValueError("Audio size, signature or checksum mismatch")
        with transaction.atomic():
            locked_owner(user, session.track_id)
            current = UploadSession.objects.select_for_update().get(pk=pk)
            if current.state != "receiving":
                raise UploadConflict()
            current.sha256 = digest
            current.state = "uploaded"
            current.save(update_fields=["sha256", "state", "updated_at"])
            return current
    except Exception:
        try:
            store.delete(session.staging_key)
        except (OSError, ValueError):
            StorageGarbage.objects.get_or_create(key=session.staging_key)
        cancel(user, pk)
        raise


@transaction.atomic
def complete(user, pk):
    session = get_object_or_404(UploadSession, pk=pk, user=user)
    owner, track = locked_owner(user, session.track_id)
    session = UploadSession.objects.select_for_update().get(pk=pk)
    if session.version_id and session.state in [
        "queued",
        "processing",
        "ready",
        "failed",
        "rejected",
    ]:
        return session
    if session.state != "uploaded" or session.expires_at <= timezone.now():
        raise UploadConflict("Upload is incomplete or expired")
    original = session.original_storage_key
    storage().promote(session.staging_key, original)
    version = MediaVersion.objects.create(
        track=track,
        original_key=original,
        original_bytes=session.expected_bytes,
        reserved_bytes=session.reserved_bytes,
        sha256=session.sha256,
    )
    asset = AudioAsset.objects.filter(track=track).first()
    first = asset is None
    if first:
        asset = AudioAsset.objects.create(
            track=track,
            original_key=original,
            original_bytes=version.original_bytes,
            reserved_bytes=version.reserved_bytes,
            duration=None,
            codec="",
            sample_rate=None,
        )
    ProcessingJob.objects.create(asset=asset if first else None, version=version)
    session.version = version
    session.staging_key = ""
    session.reserved_bytes = 0
    session.state = "queued"
    session.save(update_fields=["version", "staging_key", "reserved_bytes", "state", "updated_at"])
    return session


@transaction.atomic
def cancel(user, pk):
    session = get_object_or_404(UploadSession, pk=pk, user=user)
    owner = get_user_model().objects.select_for_update(no_key=True).get(pk=user.pk)
    Track.objects.select_for_update(no_key=True).get(pk=session.track_id)
    session = UploadSession.objects.select_for_update().get(pk=pk)
    if session.state == "ready":
        raise UploadConflict("Delete active audio through its audio endpoint")
    if session.state in ["cancelled", "expired"]:
        return session
    release = session.reserved_bytes
    if session.version_id:
        version = MediaVersion.objects.select_for_update().get(pk=session.version_id)
        if AudioAsset.objects.filter(active_version=version).exists():
            raise UploadConflict()
        release += version.reserved_bytes
        for key in (version.original_key, version.playback_key):
            if key:
                StorageGarbage.objects.get_or_create(key=key)
        version.reserved_bytes = 0
        version.state = "cancelled"
        version.save(update_fields=["reserved_bytes", "state", "updated_at"])
        ProcessingJob.objects.filter(version=version).update(state="cancelled", lease_token=None)
    for key in sorted(session.abandoned_storage_keys()):
        StorageGarbage.objects.get_or_create(key=key)
    owner.used_bytes -= release
    owner.save(update_fields=["used_bytes"])
    session.reserved_bytes = 0
    session.state = "cancelled"
    session.save(update_fields=["reserved_bytes", "state", "updated_at"])
    return session


def superseded(version):
    return (
        AudioAsset.objects.filter(
            track_id=version.track_id, active_version__created_at__gte=version.created_at
        )
        .exclude(active_version=version)
        .exists()
    )


@transaction.atomic
def retry(user, pk):
    session = get_object_or_404(UploadSession, pk=pk, user=user)
    owner, _ = locked_owner(user, session.track_id)
    session = UploadSession.objects.select_for_update().get(pk=pk)
    if session.state != "failed" or session.retries >= MAX_EXPLICIT_RETRIES:
        raise UploadConflict("Only transient failures can be retried, at most three times")
    version = (
        MediaVersion.objects.select_for_update()
        .filter(pk=session.version_id, state="failed")
        .first()
    )
    if version is None:
        raise UploadConflict("Upload has no retryable media version")
    job = ProcessingJob.objects.select_for_update().filter(version=version, state="failed").first()
    if job is None:
        raise UploadConflict("Upload has no retryable processing job")
    if superseded(version):
        raise UploadConflict("A newer version is already active")
    if (
        UploadSession.objects.filter(track_id=session.track_id, state__in=PENDING)
        .exclude(pk=pk)
        .exists()
    ):
        raise UploadConflict()
    if (
        ProcessingJob.objects.filter(
            version__track__owner=owner, state__in=["queued", "processing"]
        ).count()
        >= settings.NOCTA_MAX_PENDING_JOBS
    ):
        raise ValidationError("Pending processing limit reached")
    session.retries += 1
    session.state = "queued"
    session.error = ""
    session.save(update_fields=["retries", "state", "error", "updated_at"])
    version.state = "queued"
    version.save(update_fields=["state", "updated_at"])
    job.state = "queued"
    job.attempts = 0
    job.available_at = timezone.now()
    job.error = ""
    job.lease_until = None
    job.lease_token = None
    job.save(
        update_fields=[
            "state",
            "attempts",
            "available_at",
            "error",
            "lease_until",
            "lease_token",
            "updated_at",
        ]
    )
    return session
