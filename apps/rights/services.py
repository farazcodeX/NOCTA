from django.db import transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied

from apps.audio.models import AudioAsset, UploadSession
from apps.catalog.services import Conflict, lock_actor
from apps.catalog.models import Track
from apps.moderation import services as moderation
from apps.moderation.models import Case
from apps.moderation.policy import require_capability

from .models import RightsDecision, TrackRightsRecord
from .policy import current_record
from .terms import DECLARATION_TEXT, POLICY_VERSION, TERMS_TEXT


def statement_fields(user, payload):
    return {
        "declared_by": user,
        "policy_version": POLICY_VERSION,
        "declaration_text": DECLARATION_TEXT,
        "terms_text": TERMS_TEXT,
        "accepted_at": timezone.now(),
        "answers": payload["answers"],
        "evidence_reference": payload.get("evidence_reference", ""),
    }


def append_record(track, *, source, media_version_id=None, declaration=None, statement=None):
    """Caller holds the track lock or is creating the track in this transaction."""
    previous = current_record(track)
    if declaration:
        statement = {
            field: getattr(declaration, field)
            for field in (
                "declared_by_id",
                "policy_version",
                "declaration_text",
                "terms_text",
                "accepted_at",
                "answers",
                "evidence_reference",
            )
        }
    return TrackRightsRecord.objects.create(
        track=track,
        previous=previous,
        version=previous.version + 1 if previous else 1,
        source=source,
        media_version_id=media_version_id,
        declaration=declaration,
        **(statement or {}),
    )


def append_declaration(upload, user, payload, *, at_initiation=False):
    """Caller holds the track lock, which also serializes declaration versions."""
    previous = upload.declarations.order_by("-version").first()
    return upload.declarations.create(
        version=previous.version + 1 if previous else 1,
        at_initiation=at_initiation,
        **statement_fields(user, payload),
    )


@transaction.atomic
def reattest(user, track_id, payload, expected):
    user = lock_actor(user)
    require_capability(user, "upload")
    track = get_object_or_404(
        Track.objects.select_for_update(no_key=True), owner=user, pk=track_id, deleted=False
    )
    if not user.verified:
        raise PermissionDenied("Verify your email before submitting a declaration")
    record = current_record(track)
    if (str(record.pk) if record else None) != expected:
        raise Conflict("Rights record changed; reload and retry")
    asset = get_object_or_404(
        AudioAsset.objects.select_for_update(no_key=True), track=track, state="ready"
    )
    upload = (
        UploadSession.objects.filter(
            track=track, version_id=asset.active_version_id, user=user
        ).first()
        if asset.active_version_id
        else None
    )
    declaration = append_declaration(upload, user, payload) if upload else None
    return append_record(
        track,
        source=TrackRightsRecord.Source.DECLARED,
        media_version_id=asset.active_version_id,
        declaration=declaration,
        statement=None if declaration else statement_fields(user, payload),
    )


@transaction.atomic
def decide(actor, track_id, payload, request):
    # Reuse the copyright permission and session-bound MFA from the staff view.
    moderation.authorize(actor, "review_copyright")
    track = get_object_or_404(Track.objects.select_for_update(no_key=True), pk=track_id)
    record = current_record(track)
    if record is None or record.pk != payload["record"]:
        raise Conflict("Rights record changed; reload and retry")
    case = None
    if payload.get("case"):
        case = get_object_or_404(Case, pk=payload["case"], track=track, category="copyright")
    previous = record.decisions.order_by("-sequence").first()
    if (previous.pk if previous else None) != payload["previous_decision"]:
        raise Conflict("Rights decisions changed; reload and retry")
    decision = RightsDecision.objects.create(
        record=record,
        sequence=previous.sequence + 1 if previous else 1,
        actor=actor,
        kind=payload["kind"],
        reason=payload["reason"],
        case=case,
    )
    moderation.audit(actor, "rights.decision", decision, case, request, kind=decision.kind)
    return decision
