"""Persisted retry guards using real upload, claim and failure transitions."""

from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext

from apps.audio.models import MediaVersion, ProcessingJob
from apps.audio.services import claim_job, fail
from tests.test_audio import make_file
from tests import test_audio_pipeline as pipeline
from tests.test_audio_pipeline import client, staged, track

isolated_media = pipeline.isolated_media
owner = pipeline.owner

pytestmark = pytest.mark.django_db


@pytest.mark.parametrize("condition", ["missing_version", "missing_job", "nonfailed_job"])
def test_failed_upload_retry_requires_recoverable_job_and_version(owner, tmp_path, condition):
    api = client(owner)
    session = staged(api, track(owner), make_file(tmp_path, "wav").read())
    job = claim_job()
    assert job.version_id == session.version_id
    fail(job, terminal=True)
    session.refresh_from_db()
    owner.refresh_from_db()
    used_bytes = owner.used_bytes
    assert session.state == "failed"
    if condition == "missing_version":
        MediaVersion.objects.filter(pk=session.version_id).delete()
    elif condition == "missing_job":
        ProcessingJob.objects.filter(pk=job.pk).delete()
    else:
        ProcessingJob.objects.filter(pk=job.pk).update(state="queued")

    status_url = f"/api/v1/uploads/{session.pk}/"
    assert api.get(status_url).data["retry_allowed"] is False
    response = api.post(status_url + "retry/")
    assert response.status_code == 409
    session.refresh_from_db()
    owner.refresh_from_db()
    assert session.state == "failed" and session.retries == 0
    assert owner.used_bytes == used_bytes
    if condition != "missing_version":
        assert MediaVersion.objects.get(pk=session.version_id).state == "failed"


def test_retry_resets_a_real_failed_job_without_recharging(owner, tmp_path):
    api = client(owner)
    session = staged(api, track(owner), make_file(tmp_path, "wav").read())
    job = claim_job()
    assert job.lease_token
    fail(job, terminal=True)
    owner.refresh_from_db()
    used_bytes = owner.used_bytes
    status_url = f"/api/v1/uploads/{session.pk}/"
    assert api.get(status_url).data["retry_allowed"] is True
    assert api.post(status_url + "retry/").status_code == 202
    assert api.post(status_url + "retry/").status_code == 409
    session.refresh_from_db()
    job.refresh_from_db()
    owner.refresh_from_db()
    assert session.state == session.version.state == job.state == "queued"
    assert session.retries == 1 and job.attempts == 0
    assert job.lease_token is None and job.lease_until is None
    assert owner.used_bytes == used_bytes
    assert ProcessingJob.objects.count() == 1


def test_upload_list_prefetches_retry_jobs_without_per_row_queries(owner, tmp_path):
    api = client(owner)
    audio = make_file(tmp_path, "wav").read()

    def create_failed_upload():
        session = staged(api, track(owner), audio)
        job = claim_job()
        assert job.version_id == session.version_id
        fail(job, terminal=True)

    def verify_list(count):
        with CaptureQueriesContext(connection) as captured:
            response = api.get("/api/v1/me/uploads/?state=failed")
        assert response.status_code == 200 and response.data["count"] == count
        assert all(row["retry_allowed"] for row in response.data["results"])
        return len(captured)

    create_failed_upload()
    single = verify_list(1)
    create_failed_upload()
    create_failed_upload()
    assert verify_list(3) == single


@pytest.mark.django_db(transaction=True)
def test_concurrent_retry_only_queues_one_job_and_preserves_quota(owner, tmp_path):
    session = staged(client(owner), track(owner), make_file(tmp_path, "wav").read())
    job = claim_job()
    fail(job, terminal=True)
    owner.refresh_from_db()
    used_bytes = owner.used_bytes
    gate = Barrier(2, timeout=5)

    def retry():
        try:
            with connection.cursor() as cursor:
                cursor.execute("SET lock_timeout = '5s'")
            gate.wait()
            return client(owner).post(f"/api/v1/uploads/{session.pk}/retry/").status_code
        finally:
            connection.close()

    with ThreadPoolExecutor(max_workers=2) as pool:
        requests = [pool.submit(retry) for _ in range(2)]
        assert sorted(request.result(timeout=10) for request in requests) == [202, 409]
    session.refresh_from_db()
    owner.refresh_from_db()
    queued_job = ProcessingJob.objects.get()
    assert queued_job.pk == job.pk
    assert session.state == session.version.state == queued_job.state == "queued"
    assert session.retries == 1 and owner.used_bytes == used_bytes
