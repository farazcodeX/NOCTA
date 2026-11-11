from django.contrib.auth.models import Group, Permission
from django.core.management.base import BaseCommand
from django.db import transaction


class Command(BaseCommand):
    help = "Create least-privilege groups; never assigns users or superuser status."

    @transaction.atomic
    def handle(self, *args, **options):
        roles = {
            "Moderator": ["review_cases", "enforce_content"],
            "Copyright reviewer": ["review_cases", "review_copyright", "enforce_content"],
            "Senior moderator": [
                "review_cases",
                "enforce_content",
                "enforce_accounts",
                "review_appeals",
                "review_copyright",
            ],
            "Auditor": ["read_audit"],
        }
        for name, codes in roles.items():
            group, _ = Group.objects.get_or_create(name=name)
            group.permissions.set(
                Permission.objects.filter(content_type__app_label="moderation", codename__in=codes)
            )
        from apps.moderation.services import audit

        audit(None, "staff.roles.initialized", group, roles=list(roles))
        self.stdout.write(
            "Moderation groups initialized; assignments require an OTP-verified superuser."
        )
