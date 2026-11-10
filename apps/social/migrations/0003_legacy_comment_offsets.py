import math
from django.db import migrations


def backfill(apps, schema_editor):
    Comment = apps.get_model("social", "Comment")
    for obj in (
        Comment.objects.using(schema_editor.connection.alias).exclude(timestamp=None).iterator()
    ):
        value = obj.timestamp
        if math.isfinite(value) and 0 <= value <= 9223372036854775:
            Comment.objects.using(schema_editor.connection.alias).filter(pk=obj.pk).update(
                offset_ms=round(value * 1000)
            )


class Migration(migrations.Migration):
    dependencies = [("social", "0002_notification_activity_comment_activity_playlist_and_more")]
    operations = [migrations.RunPython(backfill, migrations.RunPython.noop)]
