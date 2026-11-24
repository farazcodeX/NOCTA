import json
import logging
import time

from django.core.management.base import BaseCommand, CommandError
from django.db import close_old_connections

from apps.accounts.email_delivery import delivery_status, process_one


class Command(BaseCommand):
    help = "Process account email deliveries or report aggregate delivery health."

    def add_arguments(self, parser):
        mode = parser.add_mutually_exclusive_group()
        mode.add_argument("--once", action="store_true")
        mode.add_argument("--status", action="store_true")

    def handle(self, *args, **options):
        if options["status"]:
            self.stdout.write(json.dumps(delivery_status(), sort_keys=True))
            return
        while True:
            close_old_connections()
            try:
                worked = process_one()
            except Exception:
                if options["once"]:
                    raise CommandError("Account email worker unavailable") from None
                logging.getLogger(__name__).error("account_email_worker_unavailable")
                worked = False
            if options["once"]:
                return
            if not worked:
                time.sleep(2)
