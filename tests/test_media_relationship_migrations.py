"""Verify same-owner and same-track media links on real PostgreSQL."""

from datetime import timedelta

import pytest
from django.contrib.auth import get_user_model
from django.db import IntegrityError, connection, transaction
from django.db.migrations.executor import MigrationExecutor
from django.utils import timezone

from apps.audio.models import AudioAsset, MediaVersion, ProcessingJob, UploadSession
from apps.catalog.models import Track

pytestmark = pytest.mark.django_db(transaction=True)
PREVIOUS = ("audio", "0003_processingjob_available_at_alter_audioasset_codec_and_more")
ENFORCED = ("audio", "0005_media_relationship_constraints")
CONSTRAINTS = {"upload_track_owner_fk", "upload_version_track_fk", "asset_active_version_track_fk"}


@pytest.fixture
def media_links():
    users = get_user_model()
    owner = users.objects.create_user(username="media-owner", email="media-owner@example.test")
    other = users.objects.create_user(username="media-other", email="media-other@example.test")
    track = Track.objects.create(owner=owner, title="Owner recording")
    other_track = Track.objects.create(owner=other, title="Other recording")
    version = MediaVersion.objects.create(
        track=track, original_key="originals/local-owner", original_bytes=12, reserved_bytes=12
    )
    other_version = MediaVersion.objects.create(
        track=other_track,
        original_key="originals/local-other",
        original_bytes=10,
        reserved_bytes=10,
    )
    asset = AudioAsset.objects.create(
        track=track,
        active_version=version,
        original_key=version.original_key,
        original_bytes=version.original_bytes,
        reserved_bytes=version.reserved_bytes,
    )
    upload = UploadSession.objects.create(
        user=owner,
        track=track,
        version=version,
        idempotency_key="local-fixture",
        expected_bytes=12,
        reserved_bytes=0,
        state="failed",
        expires_at=timezone.now() + timedelta(hours=1),
    )
    return upload, asset, other, other_version


def assert_rejected(update, constraint):
    with pytest.raises(IntegrityError) as error, transaction.atomic():
        update()
    assert error.value.__cause__.diag.constraint_name == constraint


def test_database_rejects_cross_owner_and_cross_track_media_links(media_links):
    upload, asset, other, other_version = media_links
    assert connection.vendor == "postgresql"
    assert_rejected(
        lambda: UploadSession.objects.filter(pk=upload.pk).update(user=other),
        "upload_track_owner_fk",
    )
    assert_rejected(
        lambda: UploadSession.objects.filter(pk=upload.pk).update(version=other_version),
        "upload_version_track_fk",
    )
    assert_rejected(
        lambda: AudioAsset.objects.filter(pk=asset.pk).update(active_version=other_version),
        "asset_active_version_track_fk",
    )
    assert_rejected(
        lambda: Track.objects.filter(pk=asset.track_id).update(owner=other),
        "upload_track_owner_fk",
    )

    # Django's existing SET_NULL and CASCADE lifecycle remains valid.
    version = upload.version
    ProcessingJob.objects.create(version=version, asset=asset)
    version.delete()
    upload.refresh_from_db()
    asset.refresh_from_db()
    assert upload.version_id is asset.active_version_id is None
    assert not ProcessingJob.objects.exists()
    assert MediaVersion.objects.filter(pk=other_version.pk).exists()


def test_upgrade_enforces_new_writes_before_validation_and_preserves_old_rows(media_links):
    upload, asset, other, other_version = media_links
    executor = MigrationExecutor(connection)
    latest = executor.loader.graph.leaf_nodes()
    executor.migrate([PREVIOUS])
    try:
        # Simulate previous-schema data and show that validation reports it.
        UploadSession.objects.filter(pk=upload.pk).update(version=other_version)
        MigrationExecutor(connection).migrate([ENFORCED])
        assert_rejected(
            lambda: UploadSession.objects.filter(pk=upload.pk).update(user=other),
            "upload_track_owner_fk",
        )
        with pytest.raises(IntegrityError) as error:
            MigrationExecutor(connection).migrate(latest)
        assert error.value.__cause__.diag.constraint_name == "upload_version_track_fk"
        assert UploadSession.objects.get(pk=upload.pk).version_id == other_version.pk
    finally:
        # This is the original known-good relationship in the disposable fixture.
        UploadSession.objects.filter(pk=upload.pk).update(version_id=asset.active_version_id)
        MigrationExecutor(connection).migrate(latest)

    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT conname, convalidated FROM pg_constraint WHERE conname = ANY(%s)",
            [list(CONSTRAINTS)],
        )
        assert dict(cursor.fetchall()) == dict.fromkeys(CONSTRAINTS, True)
    upload.refresh_from_db()
    asset.refresh_from_db()
    assert upload.version_id == asset.active_version_id
    assert upload.expected_bytes == asset.original_bytes == 12
