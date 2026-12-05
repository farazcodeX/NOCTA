import logging
import signal
import time

from django.core.cache import cache
from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from apps.audio.decoder import require_worker_profile
from apps.audio.services import process_one


class Command(BaseCommand):
    help = "Process NOCTA audio jobs; --once processes at most one claim"

    def add_arguments(self, parser):
        parser.add_argument("--once", action="store_true")

    def handle(self, *args, **options):
        try:
            require_worker_profile()
        except PermissionError as error:
            raise CommandError(str(error)) from None
        once = options["once"]
        stopping = False

        def stop(*_):
            nonlocal stopping
            stopping = True

        if not once:
            previous = signal.signal(signal.SIGTERM, stop)
        try:
            while not stopping:
                try:
                    cache.set("nocta-media-worker", timezone.now().isoformat(), 120)
                    if stopping:
                        break
                    worked = process_one()
                except Exception:
                    logging.getLogger(__name__).error("media_worker_unavailable")
                    worked = False
                if once:
                    return
                if not worked and not stopping:
                    time.sleep(2)
        finally:
            if not once:
                signal.signal(signal.SIGTERM, previous)
