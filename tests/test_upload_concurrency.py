"""PostgreSQL upload concurrency tests with controlled transaction interleavings."""

from concurrent.futures import ThreadPoolExecutor
from queue import Queue
from threading import Event
from time import monotonic, sleep

import pytest
from django.db import OperationalError, connection, transaction

from apps.audio import uploads
from apps.audio.cleanup import cleanup
from apps.audio.models import AudioAsset, ProcessingJob, StorageGarbage
from apps.audio.services import activate, claim_job
from apps.audio.storage import storage
from apps.catalog.models import Track
from apps.catalog.services import delete_track
from tests.test_audio import make_file
from tests import test_audio_pipeline as pipeline
from tests.test_audio_pipeline import client, staged, track

isolated_media = pipeline.isolated_media
owner = pipeline.owner

pytestmark = pytest.mark.django_db(transaction=True)


def run_operation(operation, backend, wrap=None):
    try:
        with connection.cursor() as cursor:
            cursor.execute("SET lock_timeout = '5s'")
            cursor.execute("SET statement_timeout = '8s'")
            cursor.execute("SELECT pg_backend_pid()")
            backend.put(cursor.fetchone()[0])
        if wrap is None:
            return operation(), None
        with connection.execute_wrapper(wrap):
            return operation(), None
    except OperationalError as error:
        return None, (getattr(error.__cause__, "sqlstate", None), str(error))
    finally:
        connection.close()


def blocked_by(waiting, holding):
    with connection.cursor() as cursor:
        cursor.execute("SELECT %s = ANY(pg_blocking_pids(%s))", [holding, waiting])
        return cursor.fetchone()[0]


def wait_for(predicate):
    deadline = monotonic() + 3
    while not predicate():
        assert monotonic() < deadline, "Expected PostgreSQL lock interleaving was not reached"
        sleep(0.01)


def assert_cancelled(owner, session, *, retained_bytes=0, job_deleted=False):
    version = session.version
    owner.refresh_from_db()
    session.refresh_from_db()
    version.refresh_from_db()
    job = ProcessingJob.objects.filter(version=version).first()
    assert owner.used_bytes == retained_bytes
    assert session.reserved_bytes == version.reserved_bytes == 0
    assert session.state == version.state == "cancelled"
    if job_deleted:
        assert job is None
    else:
        assert job is not None and job.state == "cancelled" and job.lease_token is None
    assert not AudioAsset.objects.filter(track=session.track, active_version__isnull=False).exists()
    assert list(StorageGarbage.objects.values_list("key", flat=True)) == [version.original_key]
    assert storage().path(version.original_key).is_file()
    assert cleanup()["files"] == 1
    assert cleanup()["files"] == 0
    assert not storage().path(version.original_key).exists()


def test_claim_and_cancel_lock_order(owner, tmp_path):
    session = staged(client(owner), track(owner), make_file(tmp_path, "wav").read())
    claim_has_lock, cancel_has_version = Event(), Event()
    resume_claim, resume_cancel = Event(), Event()

    def pause_claim(execute, sql, params, many, context):
        result = execute(sql, params, many, context)
        if (
            not claim_has_lock.is_set()
            and 'FROM "audio_processingjob"' in sql
            and "SKIP LOCKED" in sql
        ):
            claim_has_lock.set()
            assert resume_claim.wait(8)
        return result

    def pause_cancel(execute, sql, params, many, context):
        result = execute(sql, params, many, context)
        if 'FROM "audio_mediaversion"' in sql and "FOR UPDATE" in sql:
            cancel_has_version.set()
            assert resume_cancel.wait(8)
        return result

    claim_backend, cancel_backend = Queue(), Queue()
    with ThreadPoolExecutor(max_workers=2) as pool:
        try:
            claim = pool.submit(run_operation, claim_job, claim_backend, pause_claim)
            claim_pid = claim_backend.get(timeout=3)
            assert claim_has_lock.wait(3)
            cancel = pool.submit(
                run_operation,
                lambda: uploads.cancel(owner, session.pk),
                cancel_backend,
                pause_cancel,
            )
            cancel_pid = cancel_backend.get(timeout=3)
            assert claim_pid != cancel_pid
            wait_for(lambda: cancel_has_version.is_set() or blocked_by(cancel_pid, claim_pid))
            cancel_locked_version = cancel_has_version.is_set()
            resume_claim.set()
            if cancel_locked_version:
                # On the old order, force claim to wait on the version before cancel requests its job.
                wait_for(lambda: blocked_by(claim_pid, cancel_pid))
            resume_cancel.set()
            claimed, claim_error = claim.result(timeout=10)
            _, cancel_error = cancel.result(timeout=10)
        finally:
            resume_claim.set()
            resume_cancel.set()

    session.refresh_from_db()
    owner.refresh_from_db()
    version = session.version
    job = ProcessingJob.objects.get(version=version)
    asset = AudioAsset.objects.get(track=session.track)
    state = {
        "session": (session.state, session.reserved_bytes),
        "job": (job.state, job.attempts, job.lease_token is not None, job.lease_until is not None),
        "version": (version.state, version.reserved_bytes),
        "quota": owner.used_bytes,
        "cleanup_keys": list(StorageGarbage.objects.values_list("key", flat=True)),
        "original_present": storage().path(version.original_key).is_file(),
        "active_version": asset.active_version_id,
    }
    assert not claim_error and not cancel_error, (claim_error, cancel_error, state)
    # The claim transaction commits first, then cancellation clears its lease.
    assert claimed is not None and job.attempts == 1 and claimed.lease_token is not None
    assert_cancelled(owner, session)


def ordered_overlap(first_operation, second_operation, *, skip=False):
    first_holds_locks, finish_first = Event(), Event()

    def first():
        with transaction.atomic():
            result = first_operation()
            first_holds_locks.set()
            assert finish_first.wait(8)
        return result

    first_backend, second_backend = Queue(), Queue()
    with ThreadPoolExecutor(max_workers=2) as pool:
        try:
            first_task = pool.submit(run_operation, first, first_backend)
            first_pid = first_backend.get(timeout=3)
            assert first_holds_locks.wait(3)
            second_task = pool.submit(run_operation, second_operation, second_backend)
            second_pid = second_backend.get(timeout=3)
            assert first_pid != second_pid
            if skip:
                second_result, second_error = second_task.result(timeout=3)
            else:
                wait_for(lambda: blocked_by(second_pid, first_pid))
        finally:
            finish_first.set()
        first_result, first_error = first_task.result(timeout=10)
        if not skip:
            second_result, second_error = second_task.result(timeout=10)
    assert not first_error and not second_error, (first_error, second_error)
    return first_result, second_result


@pytest.mark.parametrize("other_available", [False, True], ids=["no-other-work", "other-track"])
def test_cancellation_wins_over_job_claim(owner, tmp_path, other_available):
    data = make_file(tmp_path, "wav").read()
    session = staged(client(owner), track(owner), data)
    other = staged(client(owner), track(owner), data) if other_available else None
    _, claimed = ordered_overlap(lambda: uploads.cancel(owner, session.pk), claim_job, skip=True)
    if other is None:
        assert claimed is None
    else:
        assert claimed is not None and claimed.version_id == other.version_id
        assert claimed.attempts == 1 and claimed.lease_token is not None
        # The overlapping claim must leave the other track's quota and original intact.
        assert storage().path(other.version.original_key).is_file()
    assert ProcessingJob.objects.get(version=session.version).attempts == 0
    assert_cancelled(owner, session, retained_bytes=other.version.reserved_bytes if other else 0)
    if other:
        assert storage().path(other.version.original_key).is_file()


@pytest.mark.parametrize("delete_first", [True, False], ids=["delete-first", "cancel-first"])
def test_track_delete_overlaps_upload_cancel(owner, tmp_path, delete_first):
    session = staged(client(owner), track(owner), make_file(tmp_path, "wav").read())

    def delete():
        return delete_track(owner, session.track_id)

    def cancel():
        return uploads.cancel(owner, session.pk)

    if delete_first:
        ordered_overlap(delete, cancel)
    else:
        ordered_overlap(cancel, delete)
    assert Track.objects.get(pk=session.track_id).deleted
    assert_cancelled(owner, session, job_deleted=True)


def test_cancelled_upload_cannot_activate_while_cancellation_commits(owner, tmp_path):
    session = staged(client(owner), track(owner), make_file(tmp_path, "wav").read())
    job = claim_job()
    assert job is not None and job.version_id == session.version_id and job.lease_token is not None

    def publish():
        return activate(job, {}, "playback/unpublished.mp3", [], 1, "", "encoded", {})

    _, activated = ordered_overlap(lambda: uploads.cancel(owner, session.pk), publish)
    assert activated is False
    assert_cancelled(owner, session)
