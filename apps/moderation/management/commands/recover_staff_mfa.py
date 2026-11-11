from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django_otp.plugins.otp_totp.models import TOTPDevice
from apps.accounts.sessions import revoke_all_sessions
from apps.moderation.services import audit


class Command(BaseCommand):
    help = "Offline, audited MFA recovery after independent identity verification by operations."

    def add_arguments(self, parser):
        parser.add_argument("--actor", required=True)
        parser.add_argument("--target", required=True)
        parser.add_argument("--reason", required=True)
        parser.add_argument("--confirm", action="store_true")

    @transaction.atomic
    def handle(self, *args, **options):
        User = get_user_model()
        actor = User.objects.filter(
            username=options["actor"], is_superuser=True, is_active=True
        ).first()
        target = User.objects.filter(username=options["target"], is_staff=True).first()
        if (
            not actor
            or not target
            or actor.pk == target.pk
            or not options["confirm"]
            or not options["reason"].strip()
        ):
            raise CommandError(
                "A separate active administrator, staff target, reason and confirmation are required"
            )
        revoke_all_sessions(target)
        TOTPDevice.objects.filter(user=target).delete()
        audit(actor, "mfa.recovered", target, reason=options["reason"][:1000])
        self.stdout.write(
            "Sessions revoked and devices removed; staff must enroll again. No tokens are restored."
        )
