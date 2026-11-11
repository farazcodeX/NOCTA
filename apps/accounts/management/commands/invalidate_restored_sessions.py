"""Mandatory offline recovery step before a restored database serves traffic."""

from django.contrib.auth import get_user_model
from django.contrib.sessions.models import Session
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.db.models import F
from django.utils import timezone
from apps.accounts.models import AuthSession, AccountChallenge
from apps.moderation.services import audit


class Command(BaseCommand):
    help = "Invalidate API/admin sessions and email challenges after an offline restore."

    def add_arguments(self, parser):
        parser.add_argument("--actor", required=True)
        parser.add_argument("--confirm", action="store_true")

    @transaction.atomic
    def handle(self, *args, **options):
        User = get_user_model()
        actor = User.objects.filter(
            username=options["actor"], is_active=True, is_superuser=True
        ).first()
        if not actor or not options["confirm"]:
            raise CommandError("Active administrator and offline recovery confirmation required")
        list(User.objects.select_for_update().order_by("pk").values_list("pk", flat=True))
        users = User.objects.update(token_version=F("token_version") + 1)
        sessions = AuthSession.objects.filter(revoked_at__isnull=True).update(
            revoked_at=timezone.now()
        )
        Session.objects.all().delete()
        AccountChallenge.objects.filter(consumed=False).update(consumed=True)
        from django.core.cache import cache

        cache.clear()
        audit(actor, "recovery.sessions_invalidated", actor, accounts=users, sessions=sessions)
        self.stdout.write(
            "Restored API/admin sessions and challenges invalidated; require fresh login and staff MFA before reopening."
        )
