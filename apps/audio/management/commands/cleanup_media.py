import time

from django.conf import settings
from django.core.management.base import BaseCommand

from apps.audio.models import AudioAsset, StorageGarbage
from apps.audio.services import media_path


class Command(BaseCommand):
    help = "Remove queued media and unreferenced audio files older than 24 hours"

    def handle(self, *args, **options):
        for row in StorageGarbage.objects.all().iterator():
            try:
                media_path(row.key).unlink(missing_ok=True)
            except OSError:
                continue
            row.delete()
        retained = set(AudioAsset.objects.values_list("original_key", flat=True)) | set(
            AudioAsset.objects.values_list("playback_key", flat=True)
        )
        for directory in ["originals", "playback"]:
            root = settings.MEDIA_ROOT / directory
            if not root.exists():
                continue
            for path in root.iterdir():
                key = directory + "/" + path.name
                if (
                    path.is_file()
                    and key not in retained
                    and path.stat().st_mtime < time.time() - 86400
                ):
                    path.unlink(missing_ok=True)
