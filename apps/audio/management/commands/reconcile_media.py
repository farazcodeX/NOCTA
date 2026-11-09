import json
from django.core.management.base import BaseCommand
from apps.audio.cleanup import reconcile


class Command(BaseCommand):
    help = "Check media quota ledger; --repair fixes totals within account quota"

    def add_arguments(self, parser):
        parser.add_argument("--repair", action="store_true")

    def handle(self, *args, **options):
        self.stdout.write(json.dumps(reconcile(options["repair"])))
