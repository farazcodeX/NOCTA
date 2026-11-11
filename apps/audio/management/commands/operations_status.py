import json
from django.core.management.base import BaseCommand, CommandError
from nocta.operations.metrics import snapshot


class Command(BaseCommand):
    help = "Private aggregate operations snapshot. --check fails on configured alert conditions."

    def add_arguments(self, parser):
        parser.add_argument("--check", action="store_true")

    def handle(self, *args, **options):
        try:
            result = snapshot()
        except Exception:
            self.stdout.write(
                json.dumps({"database": False, "alerts": ["dependencies_unavailable"]})
            )
            raise CommandError("Operations dependencies unavailable") from None
        self.stdout.write(json.dumps(result, sort_keys=True))
        if options["check"] and result["alerts"]:
            raise CommandError("Operational alert conditions detected")
