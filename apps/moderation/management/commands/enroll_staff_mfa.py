"""Offline provisioning: secrets go only to a newly created private file."""

import os
from pathlib import Path
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django_otp.plugins.otp_totp.models import TOTPDevice
from apps.moderation.services import audit


class Command(BaseCommand):
    help = "Provision first staff TOTP into a new mode-0600 file after independent identity verification."

    def add_arguments(self, parser):
        for name in ("actor", "target", "output", "reason"):
            parser.add_argument("--" + name, required=True)
        parser.add_argument("--confirm", action="store_true")

    def handle(self, *args, **options):
        User = get_user_model()
        output = Path(options["output"])
        if not output.is_absolute() or not options["confirm"] or not options["reason"].strip():
            raise CommandError("Absolute output path, reason and confirmation required")
        # Exclusive creation refuses existing files and symlinks; never print the seed.
        fd = None
        created = False
        try:
            with transaction.atomic():
                actor = User.objects.filter(
                    username=options["actor"], is_active=True, is_superuser=True
                ).first()
                target = (
                    User.objects.select_for_update()
                    .filter(username=options["target"], is_active=True, is_staff=True)
                    .first()
                )
                if not actor or not target or TOTPDevice.objects.filter(user=target).exists():
                    raise CommandError(
                        "Active administrator and unenrolled staff target required; use separate-admin recovery for existing devices"
                    )
                fd = os.open(output, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
                created = True
                device = TOTPDevice.objects.create(user=target, name="staff", confirmed=False)
                with os.fdopen(fd, "w") as stream:
                    fd = None
                    stream.write(device.config_url + "\n")
                    stream.flush()
                    os.fsync(stream.fileno())
                audit(
                    actor,
                    "mfa.offline_enrollment",
                    device,
                    reason=options["reason"][:1000],
                    staff=str(target.pk),
                )
        except Exception:
            if fd is not None:
                os.close(fd)
            if created:
                output.unlink(missing_ok=True)
            # Never remove a pre-existing destination on failure.
            raise
        self.stdout.write(
            "Private enrollment file created. Verify a token through staff/mfa/; transfer the file securely and remove it after enrollment."
        )
