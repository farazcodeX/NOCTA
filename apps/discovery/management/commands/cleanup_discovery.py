from datetime import timedelta
from django.conf import settings
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone
from apps.discovery.models import PlaybackSession, PlayCredit, TrackDailyStats


class Command(BaseCommand):
    help = "Expire playback attempts and purge retained metrics; --dry-run never writes"

    def add_arguments(self, parser):
        parser.add_argument("--dry-run", action="store_true")

    def handle(self, *args, **options):
        now = timezone.now()
        cutoff = now.date() - timedelta(days=settings.NOCTA_METRIC_RETENTION_DAYS - 1)
        with transaction.atomic():
            groups = [
                PlaybackSession.objects.filter(expires_at__lt=now),
                PlayCredit.objects.filter(day__lt=cutoff),
                TrackDailyStats.objects.filter(day__lt=cutoff),
            ]
            counts = [g.count() for g in groups]
            if not options["dry_run"]:
                for group in groups:
                    group.delete()
        self.stdout.write(str(dict(zip(["sessions", "credits", "daily_stats"], counts))))
