from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [("audio", "0005_media_relationship_constraints")]
    operations = [
        migrations.RunSQL(
            [
                "SET LOCAL lock_timeout = '5s'",
                "ALTER TABLE audio_uploadsession VALIDATE CONSTRAINT upload_track_owner_fk",
                "ALTER TABLE audio_uploadsession VALIDATE CONSTRAINT upload_version_track_fk",
                "ALTER TABLE audio_audioasset VALIDATE CONSTRAINT asset_active_version_track_fk",
            ],
            # PostgreSQL has no operation to unvalidate an already enforced FK.
            # The preceding constraint migration can remove the FKs on rollback.
            migrations.RunSQL.noop,
        ),
    ]
