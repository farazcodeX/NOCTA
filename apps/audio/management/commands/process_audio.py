import time
import logging
from django.core.cache import cache
from django.utils import timezone

from django.core.management.base import BaseCommand

from apps.audio.services import process_one


class Command(BaseCommand):
    help = "Process NOCTA audio jobs; --once processes at most one claim"

    def add_arguments(self, parser):
        parser.add_argument("--once", action="store_true")

    def handle(self, *args, **options):
        while True:
            try:
                cache.set("nocta-media-worker", timezone.now().isoformat(), 120)
                worked = process_one()
            except Exception:
                logging.getLogger(__name__).error("media_worker_unavailable")
                worked = False
            if options["once"]:
                return
            if not worked:
                time.sleep(2)
