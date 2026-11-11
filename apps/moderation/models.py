from django.conf import settings
from django.db import models
from functools import reduce
from operator import or_

from nocta.api import Entity

TARGETS = ["track", "playlist", "account", "comment", "repost"]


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
        max_length=24,
        choices=[
            (s, s)
            for s in [
                "abuse",
                "copyright",
                "other",
                "harassment",
                "hate",
                "spam",
                "fraud",
                "impersonation",
                "unsafe",
                "inappropriate",
            ]
        ],
    )
    case = models.ForeignKey("Case", null=True, blank=True, on_delete=models.PROTECT)
    comment = models.ForeignKey("social.Comment", null=True, blank=True, on_delete=models.PROTECT)
    repost = models.ForeignKey("social.Repost", null=True, blank=True, on_delete=models.PROTECT)
    details = models.TextField(max_length=10000)
    contact_email = models.EmailField(blank=True)
    rights_statement = models.TextField(blank=True, max_length=10000)
    status = models.CharField(
        max_length=14,
        default="open",
        choices=[(s, s) for s in ["open", "investigating", "resolved", "dismissed", "withdrawn"]],
    )

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=models.Q(pk__isnull=True)
                | models.Q(
                    track__isnull=False,
                    playlist__isnull=True,
                    account__isnull=True,
                    comment__isnull=True,
                    repost__isnull=True,
                )
                | models.Q(
                    track__isnull=True,
                    playlist__isnull=False,
                    account__isnull=True,
                    comment__isnull=True,
                    repost__isnull=True,
                )
                | models.Q(
                    track__isnull=True,
                    playlist__isnull=True,
                    account__isnull=False,
                    comment__isnull=True,
                    repost__isnull=True,
                )
                | models.Q(
                    track__isnull=True,
                    playlist__isnull=True,
                    account__isnull=True,
                    comment__isnull=False,
                    repost__isnull=True,
                )
                | models.Q(
                    track__isnull=True,
                    playlist__isnull=True,
                    account__isnull=True,
                    comment__isnull=True,
                    repost__isnull=False,
                ),
                name="report_exactly_one_target",
            )
        ]


class ModerationAction(Entity):
    report = models.ForeignKey(Report, on_delete=models.PROTECT, related_name="actions")
    staff = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    action = models.CharField(max_length=20)
    note = models.TextField(max_length=10000)


class Target(Entity):
    track = models.ForeignKey("catalog.Track", null=True, blank=True, on_delete=models.PROTECT)
    playlist = models.ForeignKey(
        "catalog.Playlist", null=True, blank=True, on_delete=models.PROTECT
    )
    account = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT
    )
    comment = models.ForeignKey("social.Comment", null=True, blank=True, on_delete=models.PROTECT)
    repost = models.ForeignKey("social.Repost", null=True, blank=True, on_delete=models.PROTECT)

    class Meta:
        abstract = True
        constraints = [
            models.CheckConstraint(
                condition=reduce(
                    or_,
                    (
                        models.Q(
                            **{name + "__isnull": False},
                            **{
                                other + "__isnull": True
                                for other in ["track", "playlist", "account", "comment", "repost"]
                                if other != name
                            },
                        )
                        for name in ["track", "playlist", "account", "comment", "repost"]
                    ),
                    models.Q(pk__isnull=True),
                ),
                name="%(class)s_one_target",
            )
        ]


class Case(Target):
    category = models.CharField(max_length=24)
    state = models.CharField(
        max_length=16,
        default="open",
        choices=[(s, s) for s in ["open", "investigating", "escalated", "resolved", "dismissed"]],
    )
    assignee = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="assigned_cases",
    )
    revision = models.PositiveIntegerField(default=0)
    resolution = models.TextField(blank=True, max_length=10000)

    class Meta(Target.Meta):
        abstract = False
        permissions = [
            ("review_cases", "Review moderation cases"),
            ("review_copyright", "Review copyright complaints"),
            ("enforce_content", "Restrict content"),
            ("enforce_accounts", "Restrict accounts"),
            ("review_appeals", "Review appeals"),
            ("read_audit", "Inspect audit history"),
            ("manage_staff", "Manage staff roles"),
        ]
        indexes = [
            models.Index(fields=["state", "created_at"]),
            models.Index(fields=["created_at", "id"], name="moderation_queue_order"),
        ]


class CopyrightComplaint(Entity):
    claimant = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    case = models.OneToOneField(Case, on_delete=models.PROTECT)
    key = models.CharField(max_length=100)
    contact_email = models.EmailField()
    claimant_name = models.CharField(max_length=200)
    rights_holder = models.CharField(max_length=200)
    work = models.TextField(max_length=4000)
    description = models.TextField(max_length=10000)
    signature = models.CharField(max_length=200)
    declarations = models.JSONField(default=dict)
    policy = models.JSONField(default=dict)
    evidence_references = models.JSONField(default=list)
    state = models.CharField(
        max_length=16,
        default="submitted",
        choices=[
            (s, s)
            for s in [
                "submitted",
                "review",
                "information",
                "accepted",
                "rejected",
                "restricted",
                "resolved",
            ]
        ],
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["claimant", "key"], name="copyright_claimant_key")
        ]


class ContentRestriction(Target):
    case = models.ForeignKey(Case, on_delete=models.PROTECT)
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="issued_content_restrictions",
    )
    kind = models.CharField(
        max_length=20, choices=[(s, s) for s in ["hide", "quarantine", "comments"]]
    )
    reason = models.TextField(max_length=10000)
    expires_at = models.DateTimeField(null=True, blank=True)
    ended_at = models.DateTimeField(null=True, blank=True)

    class Meta(Target.Meta):
        abstract = False
        constraints = Target.Meta.constraints + [
            models.UniqueConstraint(fields=["case", "kind"], name="content_case_kind")
        ]


class AccountEnforcement(Entity):
    case = models.ForeignKey(Case, on_delete=models.PROTECT)
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="issued_enforcements"
    )
    account = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="enforcements"
    )
    kind = models.CharField(
        max_length=20,
        choices=[
            (s, s) for s in ["warning", "suspend", "upload", "publish", "comment", "interaction"]
        ],
    )
    reason = models.TextField(max_length=10000)
    expires_at = models.DateTimeField(null=True, blank=True)
    ended_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["case", "kind"], name="account_case_kind")]
        indexes = [models.Index(fields=["account", "kind", "ended_at"])]


class Appeal(Entity):
    appellant = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    content_action = models.OneToOneField(
        ContentRestriction, null=True, blank=True, on_delete=models.PROTECT
    )
    account_action = models.OneToOneField(
        AccountEnforcement, null=True, blank=True, on_delete=models.PROTECT
    )
    reason = models.TextField(max_length=10000)
    state = models.CharField(
        max_length=12,
        default="pending",
        choices=[(s, s) for s in ["pending", "upheld", "reversed", "referred", "modified"]],
    )
    decision = models.TextField(blank=True, max_length=10000)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=models.Q(content_action__isnull=False, account_action__isnull=True)
                | models.Q(content_action__isnull=True, account_action__isnull=False),
                name="appeal_one_action",
            )
        ]


class AuditEvent(Entity):
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.PROTECT)
    case = models.ForeignKey(Case, null=True, on_delete=models.PROTECT)
    event = models.CharField(max_length=64)
    target = models.CharField(max_length=100)
    request_id = models.CharField(max_length=64, blank=True)
    detail = models.JSONField(default=dict)

    class Meta:
        indexes = [
            models.Index(fields=["case", "created_at", "id"], name="moderation_case_history"),
            models.Index(fields=["-created_at", "id"], name="moderation_audit_recent"),
        ]

    def save(self, *args, **kwargs):
        if not self._state.adding:
            raise ValueError("Audit records are append-only")
        return super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValueError("Audit records are append-only")


class Evidence(Entity):
    case = models.ForeignKey(Case, on_delete=models.PROTECT, related_name="evidence")
    version = models.ForeignKey("audio.MediaVersion", null=True, on_delete=models.PROTECT)
    metadata = models.JSONField(default=dict)
