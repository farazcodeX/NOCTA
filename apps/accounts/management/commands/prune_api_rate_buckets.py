from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.db.models.functions import Now

from apps.accounts.models import ApiRateBucket


class Command(BaseCommand):
    help = "Remove one bounded batch of expired API rate-limit buckets."

    def add_arguments(self, parser):
        parser.add_argument("--limit", type=int, default=10000)

    def handle(self, *args, **options):
        limit = options["limit"]
        if not 1 <= limit <= 10000:
            raise CommandError("--limit must be between 1 and 10000.")
        with transaction.atomic():
            expired = (
                ApiRateBucket.objects.filter(expires_at__lte=Now())
                .order_by("expires_at", "key")
                .select_for_update(skip_locked=True)
                .values_list("pk", flat=True)[:limit]
            )
            deleted, _ = ApiRateBucket.objects.filter(pk__in=list(expired)).delete()
        self.stdout.write(str(deleted))
