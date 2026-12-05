"""Durable PostgreSQL jobs and fenced media-version activation."""

import json
import math
import signal
import subprocess
import uuid
from datetime import timedelta

from django.conf import settings
from django.contrib.auth import get_user_model
from django.db import transaction
from django.db.models import Q
from django.utils import timezone
from rest_framework.exceptions import ValidationError, PermissionDenied

from apps.catalog.models import Track
from .decoder import InvalidMedia, inspect, output_size, peaks, run
from .models import AudioAsset, MediaVersion, ProcessingJob, StorageGarbage, UploadSession
from .storage import storage
from .uploads import cancel, complete, initiate, receive, superseded


def media_path(key):
    return storage().path(key)


def probe(path):
    with storage().workspace() as workspace:
        data = inspect(path, workspace)
    return data["duration"], data["codec"], data["sample_rate"]


def upload(track, user, uploaded):
    if not uploaded:
        raise ValidationError({"file": "Required"})
    session = initiate(user, track.pk, uploaded.size)
    try:
        receive(user, session.pk, uploaded)
        session = complete(user, session.pk)
        return AudioAsset.objects.get(track=track)
    except (ValueError, OSError) as error:
        cancel(user, session.pk)
        raise ValidationError("Invalid or incomplete audio upload") from error


@transaction.atomic
def claim_job():
    now = timezone.now()
    eligible = ProcessingJob.objects.filter(
        Q(state="queued", available_at__lte=now) | Q(state="processing", lease_until__lt=now),
        version__isnull=False,
    )
    # Upload mutations serialize on the track before locking media or job rows.
    # Lock only the track in this query, then recheck eligibility under the job lock.
    candidate = (
        eligible.select_related("version__track")
        .only("version__track__id")
        .select_for_update(of=("version__track",), no_key=True, skip_locked=True)
        .order_by("created_at")
        .first()
    )
    if candidate is None:
        return None
    job = eligible.select_for_update(skip_locked=True).filter(pk=candidate.pk).first()
    if job is None:
        return None
    job.attempts += 1
    job.state = "processing"
    job.error = ""
    job.lease_until = now + timedelta(minutes=15)
    job.lease_token = uuid.uuid4()
    job.save()
    MediaVersion.objects.filter(pk=job.version_id).update(state="processing")
    if job.asset_id:
        AudioAsset.objects.filter(pk=job.asset_id, active_version__isnull=True).update(
            state="processing"
        )
    UploadSession.objects.filter(version_id=job.version_id).update(state="processing")
    return job


def lock_work(job):
    version = MediaVersion.objects.get(pk=job.version_id)
    owner = get_user_model().objects.select_for_update(no_key=True).get(pk=version.track.owner_id)
    track = Track.objects.select_for_update(no_key=True).get(pk=version.track_id)
    current = (
        ProcessingJob.objects.select_for_update()
        .filter(pk=job.pk, lease_token=job.lease_token, state="processing")
        .first()
    )
    return owner, track, current


@transaction.atomic
def reserve_work(job, metadata):
    owner, track, current = lock_work(job)
    from apps.moderation.policy import require_capability, require_content

    require_capability(owner, "upload")
    require_content(track, "hide")
    if not current or track.deleted or track.taken_down or not owner.is_active:
        raise InvalidMedia("Upload is no longer eligible")
    version = MediaVersion.objects.select_for_update().get(pk=job.version_id)
    output = max(
        version.original_bytes, math.ceil(metadata["duration"] * settings.NOCTA_AUDIO_BITRATE / 8)
    )
    required = version.original_bytes + output + 1048576
    if owner.used_bytes - version.reserved_bytes + required > owner.quota_bytes:
        raise InvalidMedia("Storage quota exceeded during validation")
    owner.used_bytes += required - version.reserved_bytes
    owner.save(update_fields=["used_bytes"])
    version.reserved_bytes = required
    version.save(update_fields=["reserved_bytes"])


@transaction.atomic
def activate(job, metadata, key, waveform, playback_bytes, checksum, profile, rendition):
    owner, track, current = lock_work(job)
    from apps.moderation.policy import require_capability, require_content

    require_capability(owner, "upload")
    require_content(track, "hide")
    if not current or track.deleted or track.taken_down or not owner.is_active:
        return False
    version = MediaVersion.objects.select_for_update().get(pk=job.version_id)
    actual = version.original_bytes + playback_bytes + len(json.dumps(waveform).encode())
    if owner.used_bytes - version.reserved_bytes + actual > owner.quota_bytes:
        raise InvalidMedia("Actual media exceeds quota")
    owner.used_bytes += actual - version.reserved_bytes
    owner.save(update_fields=["used_bytes"])
    for name, value in metadata.items():
        setattr(version, name, value)
    version.playback_key = key
    version.playback_bytes = playback_bytes
    version.playback_sha256 = checksum
    version.playback_bitrate = (
        settings.NOCTA_AUDIO_BITRATE if profile == "encoded" else metadata["bitrate"]
    )
    version.playback_metadata = rendition
    version.profile = "mp3-v1-" + profile
    version.waveform = waveform
    version.reserved_bytes = actual
    version.state = "ready"
    version.save()
    asset, _ = AudioAsset.objects.get_or_create(
        track=track,
        defaults={
            "original_key": version.original_key,
            "original_bytes": version.original_bytes,
            "reserved_bytes": actual,
            "duration": metadata["duration"],
            "codec": metadata["codec"],
            "sample_rate": metadata["sample_rate"],
        },
    )
    for name in (
        "original_key",
        "original_bytes",
        "duration",
        "codec",
        "sample_rate",
        "waveform",
        "playback_key",
    ):
        setattr(asset, name, getattr(version, name))
    if asset.active_version_id and asset.active_version_id != version.pk:
        MediaVersion.objects.filter(pk=asset.active_version_id).update(updated_at=timezone.now())
    asset.active_version = version
    asset.reserved_bytes = actual
    asset.state = "ready"
    asset.save()
    current.state = "done"
    current.lease_until = None
    current.save()
    UploadSession.objects.filter(version=version).update(state="ready", error="")
    return True


@transaction.atomic
def fail(job, permanent=False, reason="processing_failed", terminal=False):
    try:
        owner, track, current = lock_work(job)
    except (MediaVersion.DoesNotExist, Track.DoesNotExist, get_user_model().DoesNotExist):
        return
    if not current:
        return
    version = MediaVersion.objects.select_for_update().get(pk=job.version_id)
    terminal = terminal or permanent or current.attempts >= 3
    if terminal:
        keep = 0 if permanent else version.original_bytes
        owner.used_bytes -= version.reserved_bytes - keep
        owner.save(update_fields=["used_bytes"])
        version.reserved_bytes = keep
        if permanent:
            StorageGarbage.objects.get_or_create(key=version.original_key)
    version.state = ("rejected" if permanent else "failed") if terminal else "queued"
    version.save()
    current.state = "failed" if terminal else "queued"
    current.error = "invalid_media" if permanent else reason
    current.available_at = timezone.now() + timedelta(
        seconds=settings.NOCTA_RETRY_BACKOFF * 2 ** min(current.attempts, 3)
    )
    current.lease_until = None
    current.save()
    UploadSession.objects.filter(version=version).update(state=version.state, error=current.error)
    if current.asset_id:
        AudioAsset.objects.filter(pk=current.asset_id, active_version__isnull=True).update(
            state="failed" if terminal else "queued"
        )


def discard_rendition(key):
    try:
        storage(create=False).delete(key)
    except (OSError, ValueError):
        StorageGarbage.objects.get_or_create(key=key)


def process_one():
    job = claim_job()
    if job is None:
        return False
    version = MediaVersion.objects.filter(pk=job.version_id).first()
    if not version:
        return True
    if superseded(version):
        fail(job, reason="superseded", terminal=True)
        return True
    key = "playback/" + str(version.pk) + "-" + str(job.lease_token) + ".mp3"
    reason = "processing_failed"
    permanent = False
    try:
        if job.attempts > 3:
            raise OSError("Retry limit")
        store = storage()
        with store.source(version.original_key) as source, store.workspace() as work:
            if version.sha256 and store.checksum(version.original_key) != version.sha256:
                raise InvalidMedia("Original checksum mismatch")
            with store.workspace() as probe_work:
                metadata = inspect(source, probe_work)
            reserve_work(job, metadata)
            copy = metadata["codec"] == "mp3" and metadata["channels"] <= 2
            encode = (
                ["-c:a", "copy"]
                if copy
                else ["-ac", "2", "-ar", "44100", "-b:a", str(settings.NOCTA_AUDIO_BITRATE)]
            )
            run(
                "ffmpeg",
                [
                    "-nostdin",
                    "-v",
                    "error",
                    "-xerror",
                    "-err_detect",
                    "explode",
                    "-protocol_whitelist",
                    "file,pipe",
                    "-format_whitelist",
                    "mp3,wav,flac,aac,mov,ogg",
                    "-i",
                    "/work/input",
                    "-map",
                    "0:a:0",
                    "-vn",
                    "-map_metadata",
                    "-1",
                    "-threads",
                    "1",
                    *encode,
                    "-t",
                    str(settings.MAX_AUDIO_SECONDS),
                    "-fs",
                    str(settings.NOCTA_MEDIA_SCRATCH),
                    "-y",
                    "/work/output/playback.mp3",
                ],
                source,
                work,
                timeout=480,
            )
            output = work / "playback.mp3"
            output_size(output)
            # Later subprocesses may read the rendition as input, but must
            # never receive its directory as their writable output mount.
            with store.workspace() as probe_work:
                verified = inspect(output, probe_work)
            if verified["codec"] != "mp3":
                raise InvalidMedia("Invalid playback codec")
            if abs(verified["duration"] - metadata["duration"]) > max(
                1, metadata["duration"] * 0.02
            ):
                raise InvalidMedia("Incomplete playback output")
            with store.workspace() as wave_work:
                run(
                    "ffmpeg",
                    [
                        "-nostdin",
                        "-v",
                        "error",
                        "-xerror",
                        "-protocol_whitelist",
                        "file,pipe",
                        "-f",
                        "mp3",
                        "-i",
                        "/work/input",
                        "-vn",
                        "-threads",
                        "1",
                        "-ac",
                        "1",
                        "-ar",
                        "8000",
                        "-t",
                        str(settings.MAX_AUDIO_SECONDS),
                        "-f",
                        "s16le",
                        "-y",
                        "/work/output/peaks.pcm",
                    ],
                    output,
                    wave_work,
                    timeout=120,
                )
                if (
                    sum(
                        output_size(p)
                        for directory in (work, wave_work)
                        for p in directory.iterdir()
                    )
                    > settings.NOCTA_MEDIA_SCRATCH
                ):
                    raise InvalidMedia("Scratch limit exceeded")
                pcm = wave_work / "peaks.pcm"
                # Mono 8 kHz signed 16-bit PCM must account for the inspected audio.
                size = output_size(pcm)
                if size % 2 or abs(size / 16000 - metadata["duration"]) > max(
                    1, metadata["duration"] * 0.02
                ):
                    raise InvalidMedia("Incomplete decoded audio")
                waveform = peaks(pcm)
            playback_size, _, _ = store.put_file(key, output)
            checksum = store.checksum(key)
            if not activate(
                job,
                metadata,
                key,
                waveform,
                playback_size,
                checksum,
                "copied" if copy else "encoded",
                verified,
            ):
                discard_rendition(key)
    except PermissionDenied:
        pass
    except InvalidMedia:
        permanent = True
    except subprocess.CalledProcessError as error:
        diagnostic = error.stderr or b""
        if error.returncode < 0 or error.returncode in (
            128 + signal.SIGKILL,
            128 + signal.SIGXCPU,
            128 + signal.SIGXFSZ,
        ):
            reason = "decoder_terminated"
        elif (
            error.returncode not in (126, 127)
            and not diagnostic.startswith((b"bwrap:", b"prlimit:"))
            and not any(
                message in diagnostic
                for message in (
                    b"No space left on device",
                    b"Cannot allocate memory",
                    b"Input/output error",
                )
            )
        ):
            permanent = True
    except subprocess.TimeoutExpired:
        reason = "decoder_timeout"
    except (OSError, subprocess.SubprocessError, ValueError):
        pass
    else:
        return True
    fail(job, permanent=permanent, reason=reason)
    discard_rendition(key)
    return True
