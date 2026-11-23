from django.conf import settings
from django.db import models

from nocta.api import Entity


class RightsStatement(Entity):
    declared_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.PROTECT)
    policy_version = models.CharField(max_length=40, blank=True)
    declaration_text = models.TextField(blank=True)
    terms_text = models.TextField(blank=True)
    answers = models.JSONField(default=dict)
    accepted_at = models.DateTimeField(null=True)
    evidence_reference = models.CharField(max_length=100, blank=True)

    class Meta:
        abstract = True


class UploadRightsDeclaration(RightsStatement):
    upload = models.ForeignKey(
        "audio.UploadSession", on_delete=models.PROTECT, related_name="declarations"
    )
    version = models.PositiveIntegerField()
    at_initiation = models.BooleanField(default=False)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["upload", "version"], name="rights_upload_version"),
            models.UniqueConstraint(
                fields=["upload"],
                condition=models.Q(at_initiation=True),
                name="rights_one_init_declaration",
            ),
            models.CheckConstraint(
                condition=models.Q(version__gte=1), name="rights_upload_version_positive"
            ),
        ]


class TrackRightsRecord(RightsStatement):
    class Source(models.TextChoices):
        LEGACY = "legacy_unverified"
        UNDECLARED = "undeclared"
        DECLARED = "declared"

    track = models.ForeignKey(
        "catalog.Track", on_delete=models.PROTECT, related_name="rights_records"
    )
    version = models.PositiveIntegerField()
    previous = models.OneToOneField(
        "self", null=True, on_delete=models.PROTECT, related_name="successor"
    )
    source = models.CharField(max_length=20, choices=Source.choices)
    # Historical identity survives ordinary retirement of the rendition.
    media_version_id = models.UUIDField(null=True)
    declaration = models.ForeignKey(UploadRightsDeclaration, null=True, on_delete=models.PROTECT)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["track", "version"], name="rights_track_version"),
            models.CheckConstraint(
                condition=models.Q(version__gte=1), name="rights_track_version_positive"
            ),
            models.CheckConstraint(
                condition=models.Q(version=1, previous__isnull=True)
                | models.Q(version__gt=1, previous__isnull=False),
                name="rights_track_version_has_parent",
            ),
        ]


class RightsDecision(Entity):
    class Kind(models.TextChoices):
        REVIEWED = "reviewed"
        DISPUTED = "disputed"
        REVOKED = "revoked"
        EXPIRED = "expired"
        RESOLVED = "resolved"

    record = models.ForeignKey(
        TrackRightsRecord, on_delete=models.PROTECT, related_name="decisions"
    )
    sequence = models.PositiveIntegerField()
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    kind = models.CharField(max_length=16, choices=Kind.choices)
    reason = models.TextField(max_length=10000)
    case = models.ForeignKey("moderation.Case", null=True, on_delete=models.PROTECT)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["record", "sequence"], name="rights_decision_sequence"),
            models.CheckConstraint(
                condition=models.Q(sequence__gte=1), name="rights_decision_sequence_positive"
            ),
        ]
