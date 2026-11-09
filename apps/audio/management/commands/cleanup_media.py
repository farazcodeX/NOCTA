import json
from django.core.management.base import BaseCommand
from apps.audio.cleanup import cleanup


class Command(BaseCommand):
    help = "Expire uploads, retire obsolete versions and remove unreferenced files"

    def add_arguments(self, parser):
        parser.add_argument("--dry-run", action="store_true")

    def handle(self, *args, **options):
        self.stdout.write(json.dumps(cleanup(options["dry_run"])))
