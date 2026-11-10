"""Upgrade representative M3 rows using PostgreSQL's real migration executor."""

from datetime import timedelta

import pytest
from django.db import connection
from django.db.migrations.executor import MigrationExecutor
from django.utils import timezone


@pytest.mark.django_db(transaction=True)
def test_m3_media_upgrade_preserves_accounts_catalog_and_ledger():
    executor = MigrationExecutor(connection)
    latest = executor.loader.graph.leaf_nodes()
    previous = ("audio", "0002_storagegarbage")
    executor.migrate([previous])
    # Descendant apps also roll back when audio rolls back; use the applied graph.
    executor = MigrationExecutor(connection)
    old = executor.loader.project_state(list(executor.loader.applied_migrations)).apps
    try:
        User = old.get_model("accounts", "User")
        owner = User.objects.create(
            username="upgrade-owner", email="upgrade@example.com", used_bytes=300
        )
        artist = User.objects.create(username="upgrade-artist", email="artist@example.com")
        track = old.get_model("catalog", "Track").objects.create(
            owner=owner,
            title="Existing",
            status="published",
            visibility="public",
            published_at=timezone.now(),
        )
        track.artists.add(artist)
        playlist = old.get_model("catalog", "Playlist").objects.create(
            owner=owner, title="Existing playlist", revision=7
        )
        playlist.collaborators.add(artist)
        item = old.get_model("catalog", "PlaylistItem").objects.create(
            playlist=playlist, track=track, position=0
        )
        session = old.get_model("accounts", "AuthSession").objects.create(
            user=owner,
            token_version=0,
            refresh_digest="a" * 64,
            expires_at=timezone.now() + timedelta(days=1),
            last_used_at=timezone.now(),
        )
        asset = old.get_model("audio", "AudioAsset").objects.create(
            track=track,
            original_key="originals/historical",
            playback_key="playback/historical.mp3",
            original_bytes=100,
            reserved_bytes=300,
            duration=1,
            codec="mp3",
            sample_rate=44100,
            waveform=[0.2, 0.4],
            state="ready",
        )
        job = old.get_model("audio", "ProcessingJob").objects.create(
            asset=asset, state="done", attempts=1
        )
        published_at = track.published_at
        executor = MigrationExecutor(connection)
        executor.migrate(latest)
        current = executor.loader.project_state(latest).apps
        upgraded = current.get_model("audio", "AudioAsset").objects.get(pk=asset.pk)
        version = current.get_model("audio", "MediaVersion").objects.get(
            pk=upgraded.active_version_id
        )
        assert (
            version.original_key,
            version.playback_key,
            version.reserved_bytes,
            version.waveform,
            version.state,
        ) == (asset.original_key, asset.playback_key, 300, [0.2, 0.4], "ready")
        assert version.sha256 == "" and version.profile == "legacy"
        assert (
            current.get_model("audio", "ProcessingJob").objects.get(pk=job.pk).version_id
            == version.pk
        )
        assert current.get_model("accounts", "User").objects.get(pk=owner.pk).used_bytes == 300
        assert (
            current.get_model("accounts", "AuthSession").objects.get(pk=session.pk).refresh_digest
            == "a" * 64
        )
        upgraded_track = current.get_model("catalog", "Track").objects.get(pk=track.pk)
        assert upgraded_track.published_at == published_at
        assert list(upgraded_track.artists.values_list("pk", flat=True)) == [artist.pk]
        upgraded_playlist = current.get_model("catalog", "Playlist").objects.get(pk=playlist.pk)
        assert upgraded_playlist.revision == 7
        assert list(upgraded_playlist.collaborators.values_list("pk", flat=True)) == [artist.pk]
        assert current.get_model("catalog", "PlaylistItem").objects.get(pk=item.pk).position == 0
    finally:
        MigrationExecutor(connection).migrate(latest)
