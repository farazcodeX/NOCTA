from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [("audio", "0004_media_relationship_keys")]
    operations = [
        migrations.RunSQL(
            [
                "SET LOCAL lock_timeout = '5s'",
                """
                ALTER TABLE audio_uploadsession
                  ADD CONSTRAINT upload_track_owner_fk
                  FOREIGN KEY (track_id, user_id)
                  REFERENCES catalog_track (id, owner_id)
                  DEFERRABLE INITIALLY DEFERRED NOT VALID,
                  ADD CONSTRAINT upload_version_track_fk
                  FOREIGN KEY (version_id, track_id)
                  REFERENCES audio_mediaversion (id, track_id)
                  DEFERRABLE INITIALLY DEFERRED NOT VALID
                """,
                """
                ALTER TABLE audio_audioasset
                  ADD CONSTRAINT asset_active_version_track_fk
                  FOREIGN KEY (active_version_id, track_id)
                  REFERENCES audio_mediaversion (id, track_id)
                  DEFERRABLE INITIALLY DEFERRED NOT VALID
                """,
            ],
            [
                "SET LOCAL lock_timeout = '5s'",
                "ALTER TABLE audio_audioasset DROP CONSTRAINT asset_active_version_track_fk",
                "ALTER TABLE audio_uploadsession DROP CONSTRAINT upload_version_track_fk, "
                "DROP CONSTRAINT upload_track_owner_fk",
            ],
        ),
    ]
