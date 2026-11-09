from django.conf import settings
from django.db import models

from nocta.api import Entity


class Report(Entity):
    reporter = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="reports"
    )
    track = models.ForeignKey("catalog.Track", null=True, blank=True, on_delete=models.PROTECT)
    playlist = models.ForeignKey(
        "catalog.Playlist", null=True, blank=True, on_delete=models.PROTECT
    )
    account = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="complaints",
    )
    reason = models.CharField(
        max_length=12, choices=[("abuse", "abuse"), ("copyright", "copyright"), ("other", "other")]
    )
    details = models.TextField(max_length=10000)
    contact_email = models.EmailField(blank=True)
    rights_statement = models.TextField(blank=True, max_length=10000)
    status = models.CharField(
        max_length=14,
        default="open",
        choices=[(s, s) for s in ["open", "investigating", "resolved", "dismissed"]],
    )

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=(
                    models.Q(track__isnull=False, playlist__isnull=True, account__isnull=True)
                    | models.Q(track__isnull=True, playlist__isnull=False, account__isnull=True)
                    | models.Q(track__isnull=True, playlist__isnull=True, account__isnull=False)
                ),
                name="report_exactly_one_target",
            )
        ]


class ModerationAction(Entity):
    report = models.ForeignKey(Report, on_delete=models.PROTECT, related_name="actions")
    staff = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    action = models.CharField(max_length=20)
    note = models.TextField(max_length=10000)
