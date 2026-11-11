from django.core.management.base import BaseCommand
from apps.moderation.services import expire


class Command(BaseCommand):
    help = "Record expiry of elapsed enforcement actions; read-time expiry is immediate."

    def handle(self, *args, **options):
        self.stdout.write(str(expire()))
