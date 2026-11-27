import json
import logging
import signal
import time

from django.core.management.base import BaseCommand, CommandError
from django.db import close_old_connections
from django.utils import timezone

from apps.accounts.email_delivery import delivery_status, process_one
from apps.accounts.email_runtime import (
    STALE_AFTER,
    check_release,
    heartbeat_age,
    record_heartbeat,
)


class Command(BaseCommand):
    help = "Process account email deliveries or report aggregate delivery health."

    def add_arguments(self, parser):
        mode = parser.add_mutually_exclusive_group()
        mode.add_argument("--once", action="store_true")
        mode.add_argument("--status", action="store_true")
        mode.add_argument("--health", action="store_true")
        parser.add_argument("--require-release", action="store_true")

    def handle(self, *args, **options):
        if options["health"]:
            try:
                age = heartbeat_age(timezone.now())
            except Exception:
                raise CommandError("Account email heartbeat unavailable") from None
            if age is None or age >= STALE_AFTER:
                raise CommandError("Account email heartbeat missing or stale")
            return
        if options["status"]:
            self.stdout.write(json.dumps(delivery_status(), sort_keys=True))
            return
        if options["require_release"]:
            try:
                check_release()
            except Exception:
                raise CommandError(
                    "Account email startup blocked; check SMTP TLS, migration and runtime grants"
                ) from None
        if options["once"]:
            self.run_once(continuous=False)
            return

        stopping = False

        def stop(*_):
            nonlocal stopping
            stopping = True

        previous = signal.signal(signal.SIGTERM, stop)
        try:
            while not stopping:
                if not self.run_once(continuous=True) and not stopping:
                    time.sleep(2)
        finally:
            signal.signal(signal.SIGTERM, previous)

    def run_once(self, *, continuous):
        try:
            close_old_connections()
            worked = process_one()
            if continuous:
                record_heartbeat()
            return worked
        except Exception:
            if not continuous:
                raise CommandError("Account email worker unavailable") from None
            logging.getLogger(__name__).error("account_email_worker_unavailable")
            return False
