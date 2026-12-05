from django.db import migrations


class Migration(migrations.Migration):
    atomic = False
    dependencies = [
        ("audio", "0003_processingjob_available_at_alter_audioasset_codec_and_more"),
        ("catalog", "0004_playlist_published_at"),
    ]
    operations = [
        migrations.RunSQL(
            "CREATE UNIQUE INDEX CONCURRENTLY IF NOT EXISTS track_id_owner_media_key "
            "ON catalog_track (id, owner_id)",
            "DROP INDEX CONCURRENTLY IF EXISTS track_id_owner_media_key",
        ),
        migrations.RunSQL(
            "CREATE UNIQUE INDEX CONCURRENTLY IF NOT EXISTS media_version_id_track_key "
            "ON audio_mediaversion (id, track_id)",
            "DROP INDEX CONCURRENTLY IF EXISTS media_version_id_track_key",
        ),
    ]
