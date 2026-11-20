import json
import subprocess
from datetime import timedelta

import pytest
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.utils import timezone
from rest_framework.test import APIClient

from apps.audio.models import AudioAsset, ProcessingJob
from apps.audio.services import claim_job, process_one
from apps.catalog.models import Track

from tests.rights_helpers import declaration

pytestmark = pytest.mark.django_db


@pytest.fixture
def setup_audio(tmp_path, settings):
    settings.MEDIA_ROOT = tmp_path / "media"
    user = get_user_model().objects.create_user(
        username="audio", email="audio@example.com", verified=True
    )
    track = Track.objects.create(owner=user, title="Audio", status="published", visibility="public")
    client = APIClient()
    client.force_authenticate(user)
    return client, user, track, tmp_path


def make_file(path, extension):
    dest = path / ("tone." + extension)
    subprocess.run(
        [
            "ffmpeg",
            "-nostdin",
            "-v",
            "error",
            "-f",
            "lavfi",
            "-i",
            "sine=frequency=440:duration=0.3",
            "-y",
            str(dest),
        ],
        check=True,
        capture_output=True,
    )
    return SimpleUploadedFile(dest.name, dest.read_bytes())


@pytest.mark.parametrize("extension", ["mp3", "wav", "flac", "aac", "m4a", "ogg", "opus"])
def test_formats_pipeline_and_seek(setup_audio, extension):
    client, user, track, tmp = setup_audio
    base = f"/api/v1/tracks/{track.pk}/"
    r = client.post(
        base + "audio/",
        {"file": make_file(tmp, extension), "rights_declaration": json.dumps(declaration())},
        format="multipart",
    )
    assert r.status_code == 202, r.data
    assert process_one()
    asset = AudioAsset.objects.get(track=track)
    assert asset.state == "ready", ProcessingJob.objects.get(asset=asset).error
    assert 0 < len(asset.waveform) <= 1000
    assert asset.duration > 0
    stream = client.get(base + "stream/", HTTP_RANGE="bytes=0-99")
    assert stream.status_code == 206
    body = b"".join(stream.streaming_content)
    assert len(body) == 100
    assert stream["Content-Length"] == "100"
    assert stream["Content-Range"].startswith("bytes 0-99/")
    assert client.head(base + "stream/").status_code == 200
    assert client.get(base + "stream/", HTTP_RANGE="bytes=999999999-").status_code == 416
    suffix = client.get(base + "stream/", HTTP_RANGE="bytes=-20")
    assert suffix.status_code == 206
    assert len(b"".join(suffix.streaming_content)) == 20
    assert client.get(base + "waveform/").status_code == 200
    track.visibility = "private"
    track.save()
    client.force_authenticate(None)
    assert client.get(base + "stream/").status_code == 404
    assert client.get(base + "waveform/").status_code == 404


def test_upload_failure_and_quota(setup_audio, settings):
    client, user, track, tmp = setup_audio
    url = f"/api/v1/tracks/{track.pk}/audio/"
    assert client.post(url, {"file": SimpleUploadedFile("fake.mp3", b"garbage")}).status_code == 400
    assert not AudioAsset.objects.exists()
    user.quota_bytes = 1
    user.save()
    assert client.post(url, {"file": make_file(tmp, "wav")}).status_code == 400
    user.refresh_from_db()
    assert user.used_bytes == 0
    assert not AudioAsset.objects.exists()
    assert not list((tmp / "media/originals").iterdir())
    settings.MAX_AUDIO_BYTES = 1
    assert client.post(url, {"file": make_file(tmp, "wav")}).status_code == 400


def test_worker_retry_and_lease(setup_audio):
    client, user, track, tmp = setup_audio
    client.post(f"/api/v1/tracks/{track.pk}/audio/", {"file": make_file(tmp, "wav")})
    first = claim_job()
    assert first is not None
    assert claim_job() is None
    ProcessingJob.objects.filter(pk=first.pk).update(
        lease_until=timezone.now() - timedelta(seconds=1)
    )
    second = claim_job()
    assert second.pk == first.pk
    assert second.lease_token != first.lease_token
    assert second.attempts == 2
