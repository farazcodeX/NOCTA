import array
import json
import math
import os
import subprocess
import uuid
from datetime import timedelta

from django.conf import settings
from django.contrib.auth import get_user_model
from django.db import transaction
from django.db.models import Q
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied, ValidationError

from .models import AudioAsset, ProcessingJob

FORMATS = {"mp3", "wav", "flac", "aac", "mov", "mp4", "m4a", "3gp", "3g2", "mj2", "ogg"}
CODECS = {
    "mp3",
    "aac",
    "flac",
    "vorbis",
    "opus",
    "pcm_s16le",
    "pcm_s24le",
    "pcm_s32le",
    "pcm_f32le",
    "pcm_f64le",
    "pcm_u8",
}


def media_path(key):
    root = settings.MEDIA_ROOT.resolve()
    path = (root / key).resolve()
    if root not in path.parents:
        raise ValueError("Invalid storage key")
    return path


def probe(path):
    try:
        result = subprocess.run(
            [
                "ffprobe",
                "-v",
                "error",
                "-protocol_whitelist",
                "file,pipe",
                "-format_whitelist",
                "mp3,wav,flac,aac,mov,ogg",
                "-show_entries",
                "format=duration,format_name:stream=codec_type,codec_name,sample_rate:stream_disposition=attached_pic",
                "-of",
                "json",
                str(path),
            ],
            capture_output=True,
            timeout=20,
            check=True,
        )
        data = json.loads(result.stdout)
        formats = set(data["format"]["format_name"].split(","))
        streams = data["streams"]
        audio = [s for s in streams if s.get("codec_type") == "audio"]
        duration = float(data["format"]["duration"])
        if not formats & FORMATS or len(audio) != 1 or audio[0]["codec_name"] not in CODECS:
            raise ValueError()
        if any(
            s.get("codec_type") != "audio" and not s.get("disposition", {}).get("attached_pic")
            for s in streams
        ):
            raise ValueError()
        if not math.isfinite(duration) or not 0 < duration <= settings.MAX_AUDIO_SECONDS:
            raise ValueError()
        sample_rate = int(audio[0]["sample_rate"])
        if not 8000 <= sample_rate <= 384000:
            raise ValueError()
        return duration, audio[0]["codec_name"], sample_rate
    except (subprocess.SubprocessError, ValueError, KeyError, OSError):
        raise ValidationError("Unsupported, corrupt or excessive-duration audio")


def upload(track, user, uploaded):
    if not user.verified:
        raise PermissionDenied("Email verification required")
    if not uploaded:
        raise ValidationError({"file": "Required"})
    root = settings.MEDIA_ROOT
    root.mkdir(parents=True, exist_ok=True)
    key = "originals/" + uuid.uuid4().hex
    target = media_path(key)
    target.parent.mkdir(parents=True, exist_ok=True)
    try:
        size = 0
        with target.open("xb") as output:
            for chunk in uploaded.chunks():
                size += len(chunk)
                if size > settings.MAX_AUDIO_BYTES:
                    raise ValidationError("Audio exceeds upload limit")
                output.write(chunk)
        if size == 0:
            raise ValidationError("Empty audio file")
        duration, codec, sample_rate = probe(target)
        reserve = size + math.ceil(duration * 16000) + 1048576
        with transaction.atomic():
            # Lock user then track consistently to serialize uploads and quota reservations.
            locked = get_user_model().objects.select_for_update().get(pk=user.pk)
            locked_track = type(track).objects.select_for_update().get(pk=track.pk)
            if (
                not locked.is_active
                or not locked.verified
                or locked_track.deleted
                or locked_track.taken_down
            ):
                raise PermissionDenied("Upload is no longer permitted")
            if AudioAsset.objects.filter(track=track).exists():
                raise ValidationError("Delete existing audio before replacement")
            if locked.used_bytes + reserve > locked.quota_bytes:
                raise ValidationError("Storage quota exceeded")
            asset = AudioAsset.objects.create(
                track=track,
                original_key=key,
                original_bytes=size,
                reserved_bytes=reserve,
                duration=duration,
                codec=codec,
                sample_rate=sample_rate,
            )
            ProcessingJob.objects.create(asset=asset)
            locked.used_bytes += reserve
            locked.save(update_fields=["used_bytes"])
        return asset
    except Exception:
        target.unlink(missing_ok=True)
        raise


@transaction.atomic
def claim_job():
    now = timezone.now()
    job = (
        ProcessingJob.objects.select_for_update(skip_locked=True)
        .filter(Q(state="queued") | Q(state="processing", lease_until__lt=now))
        .order_by("created_at")
        .first()
    )
    if not job:
        return None
    if job.attempts >= 3:
        job.state = "failed"
        job.error = "retry_limit"
        job.save()
        AudioAsset.objects.filter(pk=job.asset_id).update(state="failed")
        return None
    job.attempts += 1
    job.state = "processing"
    job.lease_until = now + timedelta(minutes=15)
    job.lease_token = uuid.uuid4()
    job.error = ""
    job.save()
    AudioAsset.objects.filter(pk=job.asset_id).update(state="processing")
    return job


def process_one():
    job = claim_job()
    if job is None:
        return False
    asset = AudioAsset.objects.filter(pk=job.asset_id).first()
    if not asset:
        return True
    key = "playback/" + str(asset.pk) + "-" + str(job.lease_token) + ".mp3"
    target = media_path(key)
    target.parent.mkdir(parents=True, exist_ok=True)
    temp = target.with_suffix(".tmp.mp3")
    try:
        subprocess.run(
            [
                "ffmpeg",
                "-nostdin",
                "-v",
                "error",
                "-protocol_whitelist",
                "file,pipe",
                "-format_whitelist",
                "mp3,wav,flac,aac,mov,ogg",
                "-i",
                str(media_path(asset.original_key)),
                "-map",
                "0:a:0",
                "-vn",
                "-map_metadata",
                "-1",
                "-threads",
                "1",
                "-ac",
                "2",
                "-ar",
                "44100",
                "-b:a",
                "128k",
                "-t",
                str(settings.MAX_AUDIO_SECONDS),
                "-fs",
                str(asset.reserved_bytes - asset.original_bytes),
                "-y",
                str(temp),
            ],
            capture_output=True,
            timeout=480,
            check=True,
        )
        duration, _, _ = probe(temp)
        if abs(duration - asset.duration) > max(1, asset.duration * 0.02):
            raise ValueError("Incomplete derivative")
        pcm = subprocess.run(
            [
                "ffmpeg",
                "-nostdin",
                "-v",
                "error",
                "-i",
                str(temp),
                "-vn",
                "-ac",
                "1",
                "-ar",
                "8000",
                "-t",
                str(settings.MAX_AUDIO_SECONDS),
                "-f",
                "s16le",
                "pipe:1",
            ],
            capture_output=True,
            timeout=120,
            check=True,
        ).stdout
        samples = array.array("h")
        samples.frombytes(pcm)
        if os.sys.byteorder != "little":
            samples.byteswap()
        stride = max(1, math.ceil(len(samples) / 1000))
        peaks = [
            round(max(abs(x) for x in samples[i : i + stride]) / 32768, 4)
            for i in range(0, len(samples), stride)
        ]
        os.replace(temp, target)
        with transaction.atomic():
            current = (
                ProcessingJob.objects.select_for_update()
                .filter(pk=job.pk, lease_token=job.lease_token, state="processing")
                .first()
            )
            if not current:
                target.unlink(missing_ok=True)
                return True
            AudioAsset.objects.filter(pk=asset.pk).update(
                playback_key=key, waveform=peaks, state="ready"
            )
            current.state = "done"
            current.lease_until = None
            current.save()
    except Exception:
        temp.unlink(missing_ok=True)
        target.unlink(missing_ok=True)
        with transaction.atomic():
            current = (
                ProcessingJob.objects.select_for_update()
                .filter(pk=job.pk, lease_token=job.lease_token)
                .first()
            )
            if current:
                current.state = "queued" if current.attempts < 3 else "failed"
                current.error = "processing_failed"
                current.lease_until = None
                current.save()
                AudioAsset.objects.filter(pk=asset.pk).update(
                    state="queued" if current.attempts < 3 else "failed"
                )
    return True
